# 📡 Market News Scanner

A Raspberry Pi app that scans **free** financial news feeds every 10 minutes and tags each story through a capital markets lens: equity raises (ECM), debt issuance (DCM), M&A, results, profit warnings, macro, tokenisation and AI. It removes duplicate stories, scores how important each one is, highlights your watchlist, and can send free alerts to your phone.

![Screenshot (demo mode, fictional data)](docs/screenshot.png)

## Features

- **Free sources only:** public RSS feeds (BBC, Guardian, Sky News, CNBC, MarketWatch, Bank of England) plus Google News searches for IPOs, placings, bond issuance, profit warnings, tokenisation and AI in markets
- **Capital markets tagging:** ECM, DCM, M&A, Results, Warning, Macro, Tokenisation, AI
- **Duplicate merging:** the same story from several outlets shows once, with "+2 more sources"
- **Importance score (0–10):** based on deal type, watchlist hits, tone and how many outlets cover it
- **Market mood:** a simple positive or negative tone score, by hour
- **Watchlist:** names you track are highlighted and counted
- **Feed health panel:** shows which sources are working
- **Free phone alerts** via [ntfy](https://ntfy.sh) (optional)
- **No paid APIs and no pip installs:** Python standard library and SQLite only

## Install on the Pi

```bash
cd ~
unzip ~/Downloads/market-news-scanner.zip
cd market-news-scanner
python3 -m scanner.check        # test every feed first
bash scripts/install.sh         # background service + desktop icon
```

Double-click **Market News Scanner** on the desktop, or open http://localhost:8004. It keeps scanning in the background even when the window is closed.

## Settings: `config.json`

Created on first run. Edit it, then restart with `systemctl --user restart market-news`.

| Setting | What it does |
|---|---|
| `watchlist` | Company names or keywords to highlight |
| `poll_minutes` | How often to scan (default 10) |
| `keep_days` | How long to keep stories (default 14) |
| `feeds` | Add any RSS `url`, or a Google News search as `google_news` |
| `alerts.ntfy_topic` | Your private ntfy topic name (blank = alerts off) |
| `alerts.min_score` | Alert on stories scoring at least this (default 6) |

### Phone alerts (free)
1. Install the **ntfy** app on your phone.
2. Subscribe to a hard-to-guess topic, e.g. `stephen-markets-7f3k9`.
3. Put the same name in `alerts.ntfy_topic` and restart.

You'll get a maximum of five alerts per scan: watchlist stories, plus anything scoring 6 or more.

## Try it without internet

```bash
python3 -m scanner.server --demo
```

This uses fictional companies and outlets only.

## How it works

```mermaid
flowchart LR
  A[Free RSS feeds<br/>+ Google News searches] --> B[feeds.py<br/>fetch + parse]
  B --> C[classify.py<br/>tags, tone, score]
  C --> D[store.py<br/>SQLite + merge duplicates]
  D --> E[server.py<br/>JSON API]
  E --> F[Dashboard]
  D --> G[alerts.py<br/>ntfy push]
```

## Tests

```bash
python3 -m unittest -v
```

## Notes

- Uses public headlines and summaries only, and links back to the original publisher. Paywalled sources aren't included.
- This is a personal learning project. It isn't investment advice, and it doesn't use any non-public information.

## Roadmap

- [ ] AI summaries and "why it matters" notes (optional, using a local model or an API)
- [ ] Pull deal terms (size, discount, bookrunners) out of placing announcements
- [ ] Daily email or ntfy digest at 7am

## Licence

MIT
