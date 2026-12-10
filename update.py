"""Fetch -> analyze -> store. Run daily after US market close.

    python update.py          # real data via yfinance (run on your own machine)
    python update.py --demo   # fictional demo data, no network needed
    python update.py --news   # also fetch news + AI pros/cons (needs GEMINI_API_KEY or ANTHROPIC_API_KEY)
"""
import json
import os
import sys
import time

from app import db
from app.analysis import analyze
from app.data import ROOT, fetch_one, load_demo, load_universe
from app.guru import assess, check_key, get_client
from app.news import fetch_news

NEWS_VERDICTS = {"น่าสนใจ", "ราคาใกล้เคียงมูลค่า"}  # limit AI cost to relevant names


def main():
    demo = "--demo" in sys.argv
    with_news = "--news" in sys.argv
    client = None
    if with_news and not demo:
        err = check_key()
        if err:
            sys.exit(err)
        client = get_client()
    demo_news = json.loads((ROOT / "data" / "demo_news.json").read_text()) if demo else {}
    if demo:
        db.clear()
        raws = load_demo()
    else:
        raws = None
    items = raws if demo else load_universe()
    ok = 0
    for item in items:
        try:
            raw = item if demo else fetch_one(item)
            result = analyze(raw)
            if demo and result["ticker"] in demo_news:
                result.update(demo_news[result["ticker"]])
            elif with_news and result["verdict"] in NEWS_VERDICTS:
                try:
                    news = fetch_news(result["ticker"])
                    result["news"] = news
                    result["guru"] = assess(result, news, client) if news else None
                except Exception as e:  # keep the valuation even if news/AI fails
                    print("news skipped", result["ticker"], "->", e)
            db.save(result)
            ok += 1
            if not demo:
                time.sleep(0.5)  # be polite to the free API
        except Exception as e:
            print("skip", item if not demo else item.get("ticker"), "->", e)
    print(f"done: {ok}/{len(items)} saved")


if __name__ == "__main__":
    main()
