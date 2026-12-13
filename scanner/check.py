"""Test every feed in your config and print what came back.

    python3 -m scanner.check
"""
from .engine import load_config
from .feeds import get_feed


def main():
    cfg = load_config()
    ok = 0
    for feed in cfg["feeds"]:
        try:
            items = get_feed(feed)
            ok += 1
            sample = items[0]["title"][:70] if items else "(no items right now)"
            print(f"✅ {feed['name']:<24} {len(items):>3} stories   e.g. {sample}")
        except Exception as e:
            print(f"❌ {feed['name']:<24} {type(e).__name__}: {e}")
    print(f"\n{ok}/{len(cfg['feeds'])} feeds working")


if __name__ == "__main__":
    main()
