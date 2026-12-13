"""SQLite storage with duplicate detection (same story from several outlets)."""
import difflib
import hashlib
import json
import re
import sqlite3
import threading
import time

from .classify import analyse, importance

SCHEMA = """
CREATE TABLE IF NOT EXISTS articles (
    id TEXT PRIMARY KEY,
    norm TEXT NOT NULL,
    title TEXT NOT NULL,
    link TEXT,
    summary TEXT,
    publisher TEXT,
    feed TEXT,
    sources TEXT NOT NULL DEFAULT '[]',
    published REAL,
    first_seen REAL NOT NULL,
    categories TEXT NOT NULL DEFAULT '[]',
    watch_hits TEXT NOT NULL DEFAULT '[]',
    sentiment REAL NOT NULL DEFAULT 0,
    sentiment_label TEXT NOT NULL DEFAULT 'neutral',
    score INTEGER NOT NULL DEFAULT 0,
    alerted INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_time ON articles(first_seen);
CREATE TABLE IF NOT EXISTS feed_status (
    name TEXT PRIMARY KEY,
    last_ok REAL,
    last_error TEXT,
    last_checked REAL,
    last_count INTEGER
);
"""

NORM_RE = re.compile(r"[^a-z0-9 ]+")
STOP = {"the", "a", "an", "to", "of", "in", "on", "for", "and", "as", "at", "by", "with", "is", "its", "after"}


def normalise(title):
    words = [w for w in NORM_RE.sub(" ", title.lower()).split() if w not in STOP]
    return " ".join(words)


def _stems(norm):
    """Very light stemming so 'holds' matches 'hold'."""
    return {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in norm.split()}


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.lock = threading.Lock()

    # ---------- writing ----------
    def _recent_norms(self, hours=72):
        cutoff = time.time() - hours * 3600
        return self.db.execute("SELECT id, norm FROM articles WHERE first_seen >= ?", (cutoff,)).fetchall()

    def add_items(self, items, feed_name, watchlist, now=None):
        """Insert new items; merge near-duplicates. Returns list of newly inserted ids."""
        now = time.time() if now is None else now
        new_ids = []
        with self.lock:
            recent = [(r["id"], r["norm"]) for r in self._recent_norms()]
            for it in items:
                norm = normalise(it["title"])
                if len(norm) < 8:
                    continue
                match = self._find_duplicate(norm, recent)
                if match:
                    self._merge(match, it["publisher"] or feed_name)
                    continue
                aid = hashlib.sha1(norm.encode()).hexdigest()[:16]
                info = analyse(it["title"], it.get("summary", ""), watchlist)
                self.db.execute(
                    """INSERT OR IGNORE INTO articles (id, norm, title, link, summary, publisher, feed, sources,
                       published, first_seen, categories, watch_hits, sentiment, sentiment_label, score)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (aid, norm, it["title"], it.get("link", ""), it.get("summary", ""),
                     it.get("publisher") or feed_name, feed_name,
                     json.dumps([it.get("publisher") or feed_name]),
                     it.get("published") or now, now, json.dumps(info["categories"]),
                     json.dumps(info["watch_hits"]), info["sentiment"], info["sentiment_label"], info["score"]))
                recent.append((aid, norm))
                new_ids.append(aid)
            self.db.commit()
        return new_ids

    @staticmethod
    def _find_duplicate(norm, recent):
        """Same story, reworded? Check exact match, then character and word overlap."""
        for aid, other in recent:
            if other == norm:
                return aid
        words = _stems(norm)
        for aid, other in recent:
            if abs(len(other) - len(norm)) < 25 and difflib.SequenceMatcher(None, norm, other).ratio() >= 0.86:
                return aid
            o = _stems(other)
            shared = len(words & o)
            if shared >= 5 and shared / len(words | o) >= 0.6:
                return aid
        return None

    def _merge(self, aid, publisher):
        row = self.db.execute("SELECT sources, categories, watch_hits, sentiment FROM articles WHERE id=?",
                              (aid,)).fetchone()
        if not row:
            return
        sources = json.loads(row["sources"])
        if publisher not in sources:
            sources.append(publisher)
            score = importance(json.loads(row["categories"]), json.loads(row["watch_hits"]),
                               row["sentiment"], len(sources))
            self.db.execute("UPDATE articles SET sources=?, score=? WHERE id=?", (json.dumps(sources), score, aid))

    def set_feed_status(self, name, ok, count=0, error=""):
        now = time.time()
        with self.lock:
            if ok:
                self.db.execute("""INSERT INTO feed_status (name, last_ok, last_error, last_checked, last_count)
                                   VALUES (?,?,?,?,?) ON CONFLICT(name) DO UPDATE SET last_ok=excluded.last_ok,
                                   last_error='', last_checked=excluded.last_checked, last_count=excluded.last_count""",
                                (name, now, "", now, count))
            else:
                self.db.execute("""INSERT INTO feed_status (name, last_ok, last_error, last_checked, last_count)
                                   VALUES (?,NULL,?,?,0) ON CONFLICT(name) DO UPDATE SET last_error=excluded.last_error,
                                   last_checked=excluded.last_checked""", (name, error[:200], now))
            self.db.commit()

    def mark_alerted(self, ids):
        with self.lock:
            self.db.executemany("UPDATE articles SET alerted=1 WHERE id=?", [(i,) for i in ids])
            self.db.commit()

    def prune(self, keep_days):
        with self.lock:
            self.db.execute("DELETE FROM articles WHERE first_seen < ?", (time.time() - keep_days * 86400,))
            self.db.commit()

    # ---------- reading ----------
    @staticmethod
    def _row(r):
        d = dict(r)
        for k in ("sources", "categories", "watch_hits"):
            d[k] = json.loads(d[k])
        d.pop("norm", None)
        return d

    def get(self, ids):
        if not ids:
            return []
        q = ",".join("?" * len(ids))
        return [self._row(r) for r in self.db.execute(f"SELECT * FROM articles WHERE id IN ({q})", ids)]

    def articles(self, hours=24, category=None, watch_only=False, search=None, sort="time", limit=300):
        sql = "SELECT * FROM articles WHERE first_seen >= ?"
        args = [time.time() - hours * 3600]
        if category:
            sql += " AND categories LIKE ?"
            args.append(f'%"{category}"%')
        if watch_only:
            sql += " AND watch_hits != '[]'"
        if search:
            sql += " AND (title LIKE ? OR summary LIKE ?)"
            args += [f"%{search}%", f"%{search}%"]
        sql += " ORDER BY score DESC, published DESC" if sort == "score" else " ORDER BY published DESC"
        sql += " LIMIT ?"
        args.append(limit)
        return [self._row(r) for r in self.db.execute(sql, args)]

    def stats(self, hours=24):
        rows = self.articles(hours=hours, limit=5000)
        cats, watch, by_hour = {}, {}, {}
        now = time.time()
        for r in rows:
            for c in r["categories"]:
                cats[c] = cats.get(c, 0) + 1
            for w in r["watch_hits"]:
                watch[w] = watch.get(w, 0) + 1
            h = int((now - (r["published"] or r["first_seen"])) // 3600)
            if 0 <= h < hours:
                b = by_hour.setdefault(h, {"positive": 0, "negative": 0, "neutral": 0})
                b[r["sentiment_label"]] += 1
        scored = [r["sentiment"] for r in rows if r["sentiment"] != 0]
        feeds = [dict(r) for r in self.db.execute("SELECT * FROM feed_status ORDER BY name")]
        return {
            "total": len(rows),
            "categories": cats,
            "watchlist": dict(sorted(watch.items(), key=lambda kv: -kv[1])),
            "mood": round(sum(scored) / len(scored), 2) if scored else 0,
            "positive": sum(r["sentiment_label"] == "positive" for r in rows),
            "negative": sum(r["sentiment_label"] == "negative" for r in rows),
            "by_hour": [by_hour.get(h, {"positive": 0, "negative": 0, "neutral": 0}) for h in range(hours)],
            "feeds": feeds,
        }
