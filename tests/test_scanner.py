import json
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer

from scanner import alerts, demo
from scanner.classify import analyse, categorise, sentiment, watch_hits
from scanner.engine import Scanner
from scanner.feeds import feed_url, parse, parse_date
from scanner.server import make_handler
from scanner.store import Store, normalise

RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>T</title>
<item><title>Acme prices &#163;200m placing</title><link>https://x/1</link>
<description>&lt;p&gt;Shares &lt;b&gt;fell&lt;/b&gt; 3%&lt;/p&gt;</description><pubDate>Sun, 13 Dec 2026 10:00:00 GMT</pubDate></item>
<item><title>Rates held</title><link>https://x/2</link><pubDate>Sun, 13 Dec 2026 09:00:00 +0000</pubDate></item>
</channel></rss>"""

ATOM = b"""<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><title>A</title>
<entry><title>Bond yields climb</title><link rel="alternate" href="https://y/1"/>
<updated>2026-12-13T08:00:00Z</updated><summary>Gilts sold off</summary></entry></feed>"""

GOOGLE = b"""<?xml version="1.0"?><rss version="2.0"><channel>
<item><title>Kestrel Pay plans London IPO - City Example</title><link>https://news.google.com/a</link>
<pubDate>Sun, 13 Dec 2026 07:00:00 GMT</pubDate><source url="https://c">City Example</source></item>
</channel></rss>"""


class FeedTests(unittest.TestCase):
    def test_rss(self):
        items = parse(RSS, "Test")
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["title"], "Acme prices £200m placing")
        self.assertEqual(items[0]["summary"], "Shares fell 3%")
        self.assertIsNotNone(items[0]["published"])

    def test_atom(self):
        items = parse(ATOM, "Atom")
        self.assertEqual(items[0]["link"], "https://y/1")
        self.assertEqual(items[0]["summary"], "Gilts sold off")

    def test_google_title_split(self):
        items = parse(GOOGLE, "GN", is_google=True)
        self.assertEqual(items[0]["title"], "Kestrel Pay plans London IPO")
        self.assertEqual(items[0]["publisher"], "City Example")

    def test_google_url(self):
        url = feed_url({"name": "x", "google_news": "profit warning when:2d"})
        self.assertIn("news.google.com/rss/search?q=profit%20warning", url)

    def test_bad_dates(self):
        self.assertIsNone(parse_date("not a date"))
        self.assertIsNone(parse_date(""))


class ClassifyTests(unittest.TestCase):
    def test_categories(self):
        self.assertIn("ECM", categorise("Acme launches accelerated bookbuild"))
        self.assertIn("DCM", categorise("Utility prices green bond"))
        self.assertIn("Warning", categorise("Retailer issues profit warning"))
        self.assertIn("Macro", categorise("Bank of England holds interest rates"))
        self.assertIn("Tokenisation", categorise("Second digital gilt sold"))

    def test_sentiment(self):
        self.assertGreater(sentiment("Shares surge to record high"), 0)
        self.assertLess(sentiment("Shares plunge on profit warning"), 0)
        self.assertEqual(sentiment("Company appoints chair"), 0)

    def test_watchlist_whole_words(self):
        self.assertEqual(watch_hits("BP shares fall", ["BP"]), ["BP"])
        self.assertEqual(watch_hits("BPX Energy update", ["BP"]), [])

    def test_score_rewards_watchlist_and_deals(self):
        plain = analyse("Company appoints chair", "", [])["score"]
        deal = analyse("Acme prices £1bn placing", "", ["Acme"])["score"]
        self.assertGreater(deal, plain)
        self.assertLessEqual(deal, 10)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.s = Store(":memory:")

    def item(self, title, pub="P"):
        return {"title": title, "link": "", "summary": "", "published": None, "publisher": pub}

    def test_duplicates_merge_sources(self):
        self.s.add_items([self.item("Atlas agrees £1.2bn takeover by private equity firm", "A")], "f1", [])
        new = self.s.add_items([self.item("Atlas agrees £1.2bn takeover by private equity group", "B")], "f2", [])
        self.assertEqual(new, [])
        rows = self.s.articles()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["sources"], ["A", "B"])

    def test_different_stories_kept(self):
        self.s.add_items([self.item("Acme prices placing"), self.item("Rates held by central bank")], "f", [])
        self.assertEqual(len(self.s.articles()), 2)

    def test_filters(self):
        self.s.add_items([self.item("Acme prices £200m placing"), self.item("Bond yields climb")], "f", ["Acme"])
        self.assertEqual(len(self.s.articles(category="ECM")), 1)
        self.assertEqual(len(self.s.articles(watch_only=True)), 1)
        self.assertEqual(len(self.s.articles(search="yields")), 1)

    def test_normalise(self):
        self.assertEqual(normalise("The Bank of England holds rates!"), "bank england holds rates")


class EngineTests(unittest.TestCase):
    def test_one_bad_feed_does_not_stop_scan(self):
        def fetcher(feed):
            if feed["name"] == "bad":
                raise OSError("timed out")
            return [{"title": "Acme prices £200m placing", "link": "", "summary": "", "published": None, "publisher": "Good"}]
        store = Store(":memory:")
        cfg = {"feeds": [{"name": "good", "url": "x"}, {"name": "bad", "url": "y"}], "watchlist": []}
        new = Scanner(cfg, store, fetcher=fetcher, log=lambda *a: None).scan_once()
        self.assertEqual(len(new), 1)
        status = {f["name"]: f for f in store.stats()["feeds"]}
        self.assertEqual(status["good"]["last_error"], "")
        self.assertIn("timed out", status["bad"]["last_error"])

    def test_alert_rules(self):
        cfg = {"alerts": {"min_score": 6, "watchlist_always": True}}
        self.assertTrue(alerts.should_alert({"watch_hits": ["Acme"], "score": 2}, cfg))
        self.assertFalse(alerts.should_alert({"watch_hits": [], "score": 3}, cfg))
        self.assertTrue(alerts.should_alert({"watch_hits": [], "score": 7}, cfg))
        self.assertFalse(alerts.should_alert({"watch_hits": ["Acme"], "score": 9, "alerted": 1}, cfg))


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        store = Store(":memory:")
        demo.seed(store)
        cfg = {"watchlist": demo.DEMO_WATCHLIST, "alerts": {}}
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(store, None, cfg, True))
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def get(self, path):
        return json.loads(urllib.request.urlopen(self.url + path).read())

    def test_page(self):
        self.assertIn("Market News Scanner", urllib.request.urlopen(self.url).read().decode())

    def test_articles_and_dedupe(self):
        rows = self.get("/api/articles?hours=24")
        self.assertEqual(len(rows), len(demo.SAMPLE) - 2)  # two duplicate stories merged
        self.assertTrue(any(len(r["sources"]) == 2 for r in rows))

    def test_top_sort(self):
        rows = self.get("/api/articles?hours=24&sort=score")
        self.assertEqual(rows[0]["score"], max(r["score"] for r in rows))

    def test_stats(self):
        s = self.get("/api/stats?hours=24")
        self.assertGreater(s["categories"]["ECM"], 0)
        self.assertEqual(len(s["by_hour"]), 24)


if __name__ == "__main__":
    unittest.main()
