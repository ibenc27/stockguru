"""Bulk weekly download -> EMA check -> keep only stocks that reached the EMAs (plus the user's watchlist)."""
from __future__ import annotations
import time

import pandas as pd

from .technical import TOLERANCE, analyze_weekly, sort_key

BATCH = 60
NEWS_HITS = 15
NEWS_WATCH = 10


def chunks(items, n):
    for i in range(0, len(items), n):
        yield items[i:i + n]


def yf_download_weekly(batch):
    """One request for many tickers. 8 years of weekly bars so EMA200 has time to settle."""
    import yfinance as yf
    return yf.download(batch, period="8y", interval="1wk", auto_adjust=False,
                       group_by="ticker", progress=False, threads=True)


def split_download(df, batch):
    """yfinance frame -> {ticker: DataFrame(High, Low, Close, ...)}; tickers with no data are omitted."""
    out = {}
    if df is None or len(df) == 0:
        return out
    if isinstance(df.columns, pd.MultiIndex):
        tops = set(df.columns.get_level_values(0))
        for s in batch:
            if s in tops and "Close" in df[s].columns:
                out[s] = df[s]
    elif len(batch) == 1 and "Close" in df.columns:
        out[batch[0]] = df
    return out


def select_for_news(results, hits=NEWS_HITS, watch=NEWS_WATCH):
    """All results are sorted already: take the first N hits and the first N watchlist names."""
    h = [a for a in results if a["hit"]][:hits]
    w = [a for a in results if a["watch"] and not a["hit"]][:watch]
    return h + w


def run_scan(symbols, watch=(), downloader=yf_download_weekly, names=None, batch=BATCH, pause=1.0,
             tolerance=TOLERANCE, retries=1, wait=5.0, log=print):
    """Scan `symbols` for EMA hits; always keep `watch` names. Returns stats + sorted results."""
    names = names or {}
    scan_set, watch_set = set(symbols), set(watch)
    everything = list(dict.fromkeys(list(symbols) + list(watch)))

    frames = {}
    for b in chunks(everything, batch):
        for attempt in range(retries + 1):
            try:
                frames.update(split_download(downloader(b), b))
                break
            except Exception as e:
                if attempt == retries:
                    log(f"batch failed ({b[0]}..{b[-1]}): {e}")
                else:
                    time.sleep(wait)
        if pause:
            time.sleep(pause)

    results, ok = [], 0
    for s in everything:
        info = names.get(s, {})
        a = analyze_weekly(s, frames.get(s), name=info.get("name"), sector=info.get("sector"),
                           tolerance=tolerance)
        if a is None:
            continue
        ok += 1
        a["hit"] = bool(a["reached"]) and s in scan_set
        a["watch"] = s in watch_set
        if a["hit"] or a["watch"]:
            results.append(a)

    results.sort(key=sort_key)
    for i, a in enumerate(results):
        a["order"] = i
    have = {a["ticker"] for a in results}
    return {
        "scanned": len(everything), "ok": ok,
        "hits": sum(1 for a in results if a["hit"]),
        "watch_missing": sorted(w for w in watch_set if w not in have),
        "results": results,
    }
