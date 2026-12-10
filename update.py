"""Weekly EMA89/EMA200 scan. Run daily after the US market closes.

    python update.py           # scan S&P 500 + your watchlist (real data via yfinance)
    python update.py --small   # quick run on data/universe.txt (40 stocks)
    python update.py --news    # also fetch news + AI pros/cons (GEMINI_API_KEY or ANTHROPIC_API_KEY)
    python update.py --demo    # synthetic demo data, no network

Watchlist: data/watchlist.txt and/or env EXTRA_TICKERS="AVGO,TSLA".
"""
import datetime as dt
import json
import sys

from app import db
from app.data import ROOT
from app.guru import assess, check_key, get_client
from app.news import fetch_news
from app.pipeline import enough
from app.scan import run_scan, select_for_news
from app.technical import TOLERANCE
from app.universe import get_universe, load_watchlist

META_PATH = ROOT / "data" / "meta.json"


def write_meta(**kw):
    META_PATH.write_text(json.dumps(kw, ensure_ascii=False))


def demo_frames():
    """Synthetic weekly bars with different shapes, so every code path is exercised offline."""
    import numpy as np
    import pandas as pd
    n = 300
    t = np.arange(n)
    idx = pd.date_range(end="2026-12-07", periods=n, freq="W-MON")

    def fr(close, weeks=n):
        c = np.asarray(close, dtype=float)[-weeks:]
        return pd.DataFrame({"High": c * 1.012, "Low": c * 0.988, "Close": c}, index=idx[-weeks:])

    pull = 40 * 1.008 ** t
    pull[-14:] = pull[-15] * np.linspace(0.98, 0.78, 14)            # long uptrend, then a sharp pullback
    crash = 60 * 1.006 ** t
    crash[-30:] = crash[-31] * np.linspace(0.95, 0.52, 30)          # deep drawdown, below both EMAs
    side = 100 + 6 * np.sin(t / 5.0)                                # sideways around the averages
    side[-1] = 99.0
    return {
        "DEMO1": fr(40 * 1.008 ** t),                                # steady uptrend: not reached
        "DEMO2": fr(pull),
        "DEMO3": fr(150 * 0.994 ** t),                               # long decline: below both
        "DEMO4": fr(crash),
        "DEMO5": fr(side),
        "DEMO6": fr(30 * 1.01 ** np.arange(120), weeks=120),         # recent listing: no EMA200 yet
    }


def run_demo():
    import pandas as pd
    frames = demo_frames()
    names = {k: {"name": f"บริษัทตัวอย่าง {k[-1]} (ข้อมูลสมมติ)", "sector": "ตัวอย่าง"} for k in frames}
    demo_news = json.loads((ROOT / "data" / "demo_news.json").read_text())
    df = pd.concat(frames, axis=1)
    stats = run_scan(list(frames), watch=["DEMO1", "DEMO6"], downloader=lambda b: df[[k for k in b if k in frames]],
                     names=names, pause=0)
    db.clear()
    for a in stats["results"]:
        a.update(demo_news.get(a["ticker"], {}))
        db.save(a)
    write_meta(universe="ข้อมูลสมมติ", scanned=stats["scanned"], ok=stats["ok"], hits=stats["hits"],
               watch_missing=[], tolerance=TOLERANCE)
    print(f"done: {len(stats['results'])} demo results saved ({stats['hits']} hits)")


def fill_names(results):
    """Names for shown stocks that the S&P table did not cover (watchlist extras)."""
    missing = [a for a in results if not a.get("name")]
    if not missing:
        return
    import yfinance as yf
    for a in missing:
        try:
            a["name"] = (yf.Ticker(a["ticker"]).info or {}).get("shortName")
        except Exception:
            pass


def main():
    if "--demo" in sys.argv:
        return run_demo()

    client = None
    if "--news" in sys.argv:
        err = check_key()
        if err:
            sys.exit(err)
        client = get_client()

    symbols, label, info = get_universe(small="--small" in sys.argv)
    watch = load_watchlist()
    print(f"สแกน {len(symbols)} ตัว ({label}) + ติดตามเอง {len(watch)} ตัว")
    stats = run_scan(symbols, watch, names=info, pause=1.0)
    print(f"มีข้อมูล {stats['ok']}/{stats['scanned']} ตัว, ถึงแนว EMA: {stats['hits']} ตัว")
    if stats["watch_missing"]:
        print("ไม่พบข้อมูลของ:", ", ".join(stats["watch_missing"]))

    if not enough(stats["ok"], stats["scanned"]):
        sys.exit(f"ดึงข้อมูลได้น้อยเกินไป ({stats['ok']}/{stats['scanned']}) ไม่เผยแพร่ผลรอบนี้")

    results = stats["results"]
    fill_names(results)
    if client:
        for a in select_for_news(results):
            try:
                news = fetch_news(a["ticker"])
                a["news"] = news
                a["guru"] = assess(a, news, client) if news else None
            except Exception as e:  # keep the technical data even if news/AI fails
                print("news skipped", a["ticker"], "->", e)

    db.clear()
    for a in results:
        db.save(a)
    write_meta(universe=label, scanned=stats["scanned"], ok=stats["ok"], hits=stats["hits"],
               watch_missing=stats["watch_missing"], tolerance=TOLERANCE,
               updated=dt.datetime.now().isoformat(timespec="minutes"))
    print(f"done: {len(results)} saved")


if __name__ == "__main__":
    main()
