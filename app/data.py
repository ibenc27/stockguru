"""Data fetching (yfinance, free - for personal/testing use only) and demo data."""
from __future__ import annotations
import datetime as dt
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent


def load_universe():
    """Small fallback/quick-run list (data/universe.txt)."""
    lines = (ROOT / "data" / "universe.txt").read_text().split()
    return [x.strip().upper() for x in lines if x.strip()]


def load_demo():
    return json.loads((ROOT / "data" / "demo.json").read_text())


def _g(info, *keys):
    for k in keys:
        v = info.get(k)
        if v is not None:
            return v
    return None


def equivalent_shares(info, price):
    """Share count in the same units as the quoted price.

    Multi-class companies (BRK-A/B, GOOG/GOOGL) report per-class share counts that
    do not match total company figures. Market cap / price is always consistent
    with the price we compare against (e.g. Class B for BRK-B).
    """
    mc = info.get("marketCap")
    if mc and price and price > 0:
        return mc / price
    return info.get("sharesOutstanding")


def raw_from_info(sym, info):
    price = _g(info, "currentPrice", "regularMarketPrice")
    de = info.get("debtToEquity")  # yfinance gives percent (150 = 1.5x)
    return {
        "ticker": sym,
        "name": _g(info, "shortName", "longName"),
        "sector": info.get("sector"),
        "price": price,
        "eps": _g(info, "trailingEps"),
        "bvps": info.get("bookValue"),
        "fcf": info.get("freeCashflow"),
        "shares": equivalent_shares(info, price),
        "growth": info.get("revenueGrowth"),
        "roe": info.get("returnOnEquity"),
        "net_margin": info.get("profitMargins"),
        "debt_to_equity": (de / 100.0) if de is not None else None,
        "hist_pes": [],
        "data_date": dt.date.today().isoformat(),
    }


def fetch_info(sym):
    """Stage 1: one request per ticker (fundamentals snapshot, no history)."""
    import yfinance as yf
    return raw_from_info(sym, yf.Ticker(sym).info or {})


def fetch_hist_pes(sym):
    """Stage 2: historical year-end P/E ratios (needs statements + price history)."""
    import pandas as pd
    import yfinance as yf

    t = yf.Ticker(sym)
    pes = []
    try:
        inc = t.income_stmt
        if "Diluted EPS" in inc.index:
            prices = t.history(period="7y", interval="1mo")["Close"]
            prices.index = prices.index.tz_localize(None)
            for d, eps in inc.loc["Diluted EPS"].items():
                d = pd.Timestamp(d).tz_localize(None)
                past = prices[prices.index <= d]
                if eps and eps > 0 and len(past):
                    pes.append(float(past.iloc[-1]) / float(eps))
    except Exception:
        pass  # optional; DCF and Graham still work
    return pes


def fetch_one(sym):
    raw = fetch_info(sym)
    raw["hist_pes"] = fetch_hist_pes(sym)
    return raw
