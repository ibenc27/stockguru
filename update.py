"""Scan -> analyze -> store. Run daily after US market close.

    python update.py           # scan S&P 500 (real data via yfinance)
    python update.py --small   # quick run on data/universe.txt (40 stocks)
    python update.py --news    # also fetch news + AI pros/cons (GEMINI_API_KEY or ANTHROPIC_API_KEY)
    python update.py --demo    # fictional demo data, no network
"""
import datetime as dt
import json
import sys

from app import db
from app.analysis import analyze
from app.data import ROOT, fetch_hist_pes, fetch_info, load_demo
from app.guru import assess, check_key, get_client
from app.news import fetch_news
from app.pipeline import enough, run_scan, select_for_news
from app.universe import get_universe

META_PATH = ROOT / "data" / "meta.json"


def write_meta(**kw):
    META_PATH.write_text(json.dumps(kw, ensure_ascii=False))


def run_demo():
    demo_news = json.loads((ROOT / "data" / "demo_news.json").read_text())
    db.clear()
    n = 0
    for raw in load_demo():
        result = analyze(raw)
        result.update(demo_news.get(result["ticker"], {}))
        db.save(result)
        n += 1
    write_meta(universe="ข้อมูลสมมติ", scanned=n, ok=n, shortlist=n)
    print(f"done: {n} demo stocks saved")


def main():
    if "--demo" in sys.argv:
        return run_demo()

    client = None
    if "--news" in sys.argv:
        err = check_key()
        if err:
            sys.exit(err)
        client = get_client()

    symbols, label = get_universe(small="--small" in sys.argv)
    print(f"สแกน {len(symbols)} ตัว ({label})")
    stats = run_scan(symbols, fetch_info, fetch_hist_pes, pause=0.3)
    print(f"ด่าน 1: ดึงได้ {stats['ok']}/{stats['scanned']} ตัว, ผ่านเข้าด่าน 2: {stats['shortlist']} ตัว")

    if not enough(stats["ok"], stats["scanned"]):
        sys.exit(f"ดึงข้อมูลได้น้อยเกินไป ({stats['ok']}/{stats['scanned']}) ไม่เผยแพร่ผลรอบนี้")

    results = stats["results"]
    if client:
        for a in select_for_news(results):
            try:
                news = fetch_news(a["ticker"])
                a["news"] = news
                a["guru"] = assess(a, news, client) if news else None
            except Exception as e:  # keep the valuation even if news/AI fails
                print("news skipped", a["ticker"], "->", e)

    db.clear()
    for a in results:
        db.save(a)
    write_meta(universe=label, scanned=stats["scanned"], ok=stats["ok"], shortlist=stats["shortlist"],
               updated=dt.datetime.now().isoformat(timespec="minutes"))
    print(f"done: {len(results)} saved")


if __name__ == "__main__":
    main()
