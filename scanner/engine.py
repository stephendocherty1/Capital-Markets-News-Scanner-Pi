"""The scanning loop: fetch every feed, store, alert, tidy up."""
import json
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import alerts
from .feeds import get_feed
from .store import Store

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = Path(__file__).with_name("config.json")
USER_CONFIG = ROOT / "config.json"          # your editable copy (kept off GitHub)
DB_PATH = ROOT / "data" / "news.db"


def load_config(path=None):
    path = Path(path) if path else USER_CONFIG
    if not path.exists() and path == USER_CONFIG:
        shutil.copy(DEFAULT_CONFIG, USER_CONFIG)
    with open(path) as f:
        return json.load(f)


class Scanner:
    def __init__(self, config, store, fetcher=get_feed, log=print):
        self.cfg = config
        self.store = store
        self.fetcher = fetcher
        self.log = log
        self.last_scan = None
        self.next_scan = None
        self.scanning = False
        self.wake = threading.Event()

    def _one(self, feed):
        try:
            items = self.fetcher(feed)
            new = self.store.add_items(items, feed["name"], self.cfg.get("watchlist", []))
            self.store.set_feed_status(feed["name"], True, len(items))
            return new
        except Exception as e:  # one bad feed must never stop the scan
            self.store.set_feed_status(feed["name"], False, error=f"{type(e).__name__}: {e}")
            return []

    def scan_once(self):
        self.scanning = True
        t0 = time.time()
        try:
            with ThreadPoolExecutor(max_workers=4) as pool:
                new_ids = [i for ids in pool.map(self._one, self.cfg.get("feeds", [])) for i in ids]
            self._alert(new_ids)
            self.store.prune(self.cfg.get("keep_days", 14))
            self.last_scan = time.time()
            self.log(f"Scan done: {len(new_ids)} new stories in {self.last_scan - t0:.1f}s")
            return new_ids
        finally:
            self.scanning = False

    def _alert(self, new_ids):
        topic = self.cfg.get("alerts", {}).get("ntfy_topic", "").strip()
        if not topic or not new_ids:
            return
        sent = []
        hits = [a for a in self.store.get(new_ids) if alerts.should_alert(a, self.cfg)]
        for a in sorted(hits, key=lambda a: -a["score"])[:5]:  # never spam: max 5 per scan
            try:
                if alerts.send(topic, a):
                    sent.append(a["id"])
            except Exception as e:
                self.log(f"Alert failed: {e}")
        self.store.mark_alerted(sent)

    def run_forever(self):
        interval = max(2, int(self.cfg.get("poll_minutes", 10))) * 60
        while True:
            self.scan_once()
            self.next_scan = time.time() + interval
            self.wake.wait(interval)
            self.wake.clear()

    def trigger(self):
        self.wake.set()
