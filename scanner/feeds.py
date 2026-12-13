"""Fetch and parse free RSS / Atom feeds. Standard library only."""
import html
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

USER_AGENT = "Mozilla/5.0 (X11; Linux aarch64) MarketNewsScanner/1.0 (+personal project)"
GOOGLE_NEWS = "https://news.google.com/rss/search?q={q}&hl=en-GB&gl=GB&ceid=GB:en"
TAG_RE = re.compile(r"<[^>]+>")
SPACE_RE = re.compile(r"\s+")


def feed_url(feed):
    """A feed is either a plain RSS url or a Google News search query."""
    if feed.get("google_news"):
        return GOOGLE_NEWS.format(q=urllib.parse.quote(feed["google_news"]))
    return feed["url"]


def fetch(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                               "Accept": "application/rss+xml, application/xml, text/xml, */*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def clean(text, limit=400):
    text = html.unescape(TAG_RE.sub(" ", text or ""))
    text = SPACE_RE.sub(" ", text).strip()
    return text[:limit] + ("…" if len(text) > limit else "")


def parse_date(value):
    if not value:
        return None
    value = value.strip()
    try:
        dt = parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError):
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _child(el, name):
    for c in el:
        if _local(c.tag) == name:
            return c
    return None


def _text(el, *names):
    for n in names:
        c = _child(el, n)
        if c is not None and (c.text or "").strip():
            return c.text.strip()
    return ""


def split_google_title(title, source_hint=""):
    """Google News titles look like 'Headline - Publisher'."""
    if " - " in title:
        head, pub = title.rsplit(" - ", 1)
        if len(pub) <= 60:
            return head.strip(), pub.strip()
    return title, source_hint


def parse(xml_bytes, feed_name="", is_google=False):
    """Return a list of dicts: title, link, summary, published, publisher."""
    root = ET.fromstring(xml_bytes)
    items = []
    if _local(root.tag) == "feed":  # Atom
        entries = [e for e in root if _local(e.tag) == "entry"]
        for e in entries:
            link_el = next((c for c in e if _local(c.tag) == "link" and c.get("rel", "alternate") == "alternate"), None)
            items.append({
                "title": clean(_text(e, "title"), 300),
                "link": link_el.get("href") if link_el is not None else "",
                "summary": clean(_text(e, "summary", "content")),
                "published": parse_date(_text(e, "published", "updated")),
                "publisher": feed_name,
            })
    else:  # RSS 2.0 (and RDF-ish)
        channel = _child(root, "channel")
        parent = channel if channel is not None else root
        for it in [c for c in parent if _local(c.tag) == "item"] + [c for c in root if _local(c.tag) == "item"]:
            title = clean(_text(it, "title"), 300)
            publisher = feed_name
            src = _child(it, "source")
            if is_google:
                title, publisher = split_google_title(title, (src.text or "").strip() if src is not None else feed_name)
            items.append({
                "title": title,
                "link": _text(it, "link", "guid"),
                "summary": "" if is_google else clean(_text(it, "description", "encoded")),
                "published": parse_date(_text(it, "pubDate", "date")),
                "publisher": publisher,
            })
    return [i for i in items if i["title"]]


def get_feed(feed):
    """Fetch one configured feed. Raises on network / parse errors."""
    data = fetch(feed_url(feed))
    return parse(data, feed["name"], is_google=bool(feed.get("google_news")))
