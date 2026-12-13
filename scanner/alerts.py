"""Free phone alerts via ntfy.sh (install the ntfy app and subscribe to your topic)."""
import urllib.request

EMOJI = {"ECM": "chart_with_upwards_trend", "DCM": "bank", "Warning": "warning", "M&A": "handshake",
         "Macro": "globe_with_meridians", "Tokenisation": "link", "AI": "robot", "Results": "bar_chart"}


def should_alert(article, cfg):
    if article.get("alerted"):
        return False
    a = cfg.get("alerts", {})
    if a.get("watchlist_always", True) and article["watch_hits"]:
        return True
    return article["score"] >= a.get("min_score", 6)


def send(topic, article, timeout=10):
    """Post one alert. Header values must be plain ASCII, so the title goes in the body."""
    cats = article["categories"]
    tags = ",".join(EMOJI[c] for c in cats if c in EMOJI) or "newspaper"
    label = " / ".join(cats) or "News"
    if article["watch_hits"]:
        label = "Watchlist: " + ", ".join(article["watch_hits"])
    body = f"{article['title']}\n{article['publisher']} · score {article['score']}/10".encode("utf-8")
    headers = {"Title": label.encode("ascii", "ignore").decode(), "Tags": tags,
               "Priority": "high" if article["score"] >= 8 else "default"}
    if article.get("link"):
        headers["Click"] = article["link"]
    req = urllib.request.Request(f"https://ntfy.sh/{topic}", data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status == 200
