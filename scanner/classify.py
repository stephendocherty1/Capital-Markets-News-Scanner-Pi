"""Rule-based tagging, sentiment and importance scoring. Free, offline, no AI API.

Categories are tuned for a capital markets lens: equity raises (ECM),
debt issuance (DCM), M&A, results, warnings, macro and tokenisation.
"""
import re

CATEGORIES = {
    "ECM": [r"\bipos?\b", r"\bflotation\b", r"\bfloat(s|ed|ing)?\b", r"\bplacings?\b", r"\brights issue",
            r"\bbookbuild", r"\bfund ?rais", r"\braises? £", r"\braised £", r"\bsecondary offering",
            r"\bshare sale", r"\blisting\b", r"\blists? (in|on)\b", r"\bpre-ipo\b", r"\bsell-?down\b",
            r"\bblock trade", r"\bequity raise"],
    "DCM": [r"\bbonds?\b", r"\bnotes? offering", r"\bdebt (sale|offering|issue|issuance)", r"\beurobond",
            r"\bgilts?\b", r"\bissuance\b", r"\bcoupon\b", r"\bgreen bond", r"\bconvertible", r"\byields?\b",
            r"\bcredit rating", r"\brefinanc"],
    "M&A": [r"\btakeover", r"\bacquisition", r"\bacquire[sd]?\b", r"\bmerger", r"\bbids? for\b", r"\boffer for\b",
            r"\bbuyout", r"\bdeal to buy\b", r"\bagreed to buy\b", r"\bstake in\b", r"\bprivate equity"],
    "Results": [r"\bresults\b", r"\btrading update", r"\bearnings", r"\bprofits?\b", r"\brevenue",
                r"\bsales (rose|fell|up|down)", r"\bguidance\b", r"\bdividend", r"\bbuyback"],
    "Warning": [r"\bprofit warning", r"\bwarns?\b", r"\bcuts? (guidance|forecast|outlook)", r"\bdowngrad",
                r"\badministration\b", r"\binsolven", r"\bjob cuts?\b", r"\blayoffs?\b", r"\bplunge", r"\bslump"],
    "Macro": [r"\binterest rates?\b", r"\binflation\b", r"\bbank of england\b", r"\bboe\b", r"\bfed(eral reserve)?\b",
              r"\becb\b", r"\bgdp\b", r"\bcpi\b", r"\bunemployment\b", r"\brecession\b", r"\bbudget\b",
              r"\bchancellor\b", r"\btariffs?\b", r"\bsterling\b", r"\bpound\b"],
    "Tokenisation": [r"\btokeni[sz]", r"\bdigital (gilt|bond|securities|assets?)\b", r"\bblockchain\b",
                     r"\bdlt\b", r"\bstablecoins?\b", r"\bcrypto"],
    "AI": [r"\bai\b", r"\bartificial intelligence\b", r"\bgenerative\b", r"\bllms?\b", r"\bchatbot",
           r"\bmachine learning\b", r"\bautomation\b"],
}
COMPILED = {k: [re.compile(p, re.I) for p in v] for k, v in CATEGORIES.items()}

POSITIVE = {"rise", "rises", "rose", "rising", "gain", "gains", "gained", "jump", "jumps", "jumped", "surge", "surges",
            "surged", "soar", "soars", "soared", "beat", "beats", "record", "strong", "stronger", "growth", "grow",
            "grows", "upgrade", "upgraded", "boost", "boosts", "boosted", "rally", "rallies", "profit", "profits",
            "higher", "win", "wins", "success", "successful", "oversubscribed", "upbeat", "recovery", "rebound",
            "optimism", "optimistic", "expands", "expansion", "approval", "approved", "outperform"}
NEGATIVE = {"fall", "falls", "fell", "falling", "drop", "drops", "dropped", "slump", "slumps", "slumped", "plunge",
            "plunges", "plunged", "tumble", "tumbles", "tumbled", "loss", "losses", "miss", "misses", "missed",
            "weak", "weaker", "warning", "warns", "warn", "cut", "cuts", "downgrade", "downgraded", "lower",
            "crisis", "fears", "fear", "concern", "concerns", "risk", "risks", "slowdown", "recession", "debt",
            "default", "collapse", "collapses", "collapsed", "probe", "fine", "fined", "layoffs", "redundancies",
            "insolvency", "administration", "struggle", "struggles", "pulled", "postponed", "scrapped", "delay",
            "delayed", "inflation", "tariffs", "underperform"}
WORD_RE = re.compile(r"[a-z]+")


def categorise(text):
    return [cat for cat, pats in COMPILED.items() if any(p.search(text) for p in pats)]


def sentiment(text):
    """Return a score from -1 (negative) to +1 (positive)."""
    words = WORD_RE.findall(text.lower())
    pos = sum(w in POSITIVE for w in words)
    neg = sum(w in NEGATIVE for w in words)
    if pos + neg == 0:
        return 0.0
    return round((pos - neg) / (pos + neg), 2)


def sentiment_label(score):
    if score >= 0.25:
        return "positive"
    if score <= -0.25:
        return "negative"
    return "neutral"


def watch_hits(text, watchlist):
    hits = []
    for name in watchlist:
        if re.search(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", text, re.I):
            hits.append(name)
    return hits


WEIGHTS = {"ECM": 3, "DCM": 3, "Warning": 2, "M&A": 2, "Tokenisation": 2, "AI": 1, "Macro": 1, "Results": 1}


def importance(categories, hits, sent, sources=1):
    """0-10 score used for ranking and phone alerts."""
    score = 1
    score += max((WEIGHTS.get(c, 0) for c in categories), default=0)
    score += min(2, len(categories) - 1) if categories else 0
    score += 3 if hits else 0
    score += 1 if abs(sent) >= 0.5 else 0
    score += min(2, sources - 1)
    return min(10, score)


def analyse(title, summary, watchlist, sources=1):
    text = f"{title}. {summary}"
    cats = categorise(text)
    hits = watch_hits(text, watchlist)
    sent = sentiment(title + " " + summary[:200])
    return {
        "categories": cats,
        "watch_hits": hits,
        "sentiment": sent,
        "sentiment_label": sentiment_label(sent),
        "score": importance(cats, hits, sent, sources),
    }
