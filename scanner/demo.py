"""Made-up sample headlines, for trying the dashboard without internet access.
Every company, outlet and story here is fictional."""
import random
import time

DEMO_WATCHLIST = ["Northwind", "Atlas Logistics", "Kestrel Pay", "Harbour Retail", "Orion Biotech"]

SAMPLE = [
    ("Northwind Energy prices £450m placing at 4% discount after accelerated bookbuild", "Demo Wire", 0.5),
    ("Central bank holds interest rates as inflation eases", "Sample Business", 1.2),
    ("Central bank keeps interest rates on hold as inflation slows", "Example Times", 1.4),
    ("Harbour Retail issues profit warning as Christmas sales slump", "Sample Business", 2.0),
    ("Fintech firm Kestrel Pay confirms plans for London IPO in spring", "Demo Wire", 2.6),
    ("Mapleton Bank launches AI assistant for corporate banking clients", "Example Times", 3.1),
    ("Treasury of Avalonia sells second digital bond in tokenisation push", "Demo Wire", 3.8),
    ("Greenfield Water raises £600m with oversubscribed green bond", "Mock Markets", 4.5),
    ("Index rises to record high as miners rally", "Sample Business", 5.0),
    ("Atlas Logistics agrees £1.2bn takeover by private equity firm", "Example Times", 5.6),
    ("Atlas Logistics agrees £1.2bn takeover by private equity group", "Mock Markets", 5.9),
    ("Mapleton Bank trading update beats forecasts on strong wealth growth", "Sample Business", 6.4),
    ("Currency falls against dollar after weak GDP figures", "Mock Markets", 7.0),
    ("Orion Biotech shares plunge after rights issue priced at steep discount", "Demo Wire", 7.7),
    ("Cedar Insurance announces £1.5bn share buyback alongside results", "Sample Business", 8.3),
    ("Investment banks turn to generative AI to automate deal workflows", "Example Times", 9.0),
    ("Bond yields climb as policymakers signal caution", "Mock Markets", 10.2),
    ("Pinecrest Oil refinances $3bn revolving credit facility", "Mock Markets", 11.5),
    ("Retailer Copper & Co enters administration, 900 jobs at risk", "Sample Business", 12.8),
    ("Exchange reports busiest week for listings this year", "Demo Wire", 14.0),
    ("Skyline Aero upgrades guidance again as airline demand soars", "Example Times", 15.5),
    ("Stablecoin rules finalised by regulator", "Demo Wire", 17.0),
    ("Bramble Foods completes £800m sell-down of stake via block trade", "Demo Wire", 18.4),
    ("Inflation data lifts hopes of rate cut", "Example Times", 20.0),
    ("Vireo Pharma prices $2bn multi-tranche bond offering", "Mock Markets", 21.5),
    ("Pinecrest Oil shares fall as oil price slides on oversupply fears", "Sample Business", 23.0),
]


def seed(store, now=None):
    now = time.time() if now is None else now
    rng = random.Random(7)
    for title, pub, hours_ago in SAMPLE:
        t = now - hours_ago * 3600
        item = {"title": title, "link": "", "summary": "", "published": t, "publisher": pub}
        store.add_items([item], pub, DEMO_WATCHLIST, now=t)
    for name in ["Demo Wire", "Sample Business", "Example Times", "Mock Markets"]:
        store.set_feed_status(name, True, rng.randint(10, 60))
