"""Funnel: cheap stage-1 scan of everything -> deep stage-2 on the promising few -> news on the best."""
from __future__ import annotations
import time

from .analysis import analyze

STAGE1_MIN_QUALITY = 50
SHORTLIST_CAP = 150
NEWS_LIMIT = 15
NEWS_VERDICTS = {"น่าสนใจ", "ราคาใกล้เคียงมูลค่า"}


def passes_stage1(a):
    """Loose gate: decent quality and not above every valuation method's value."""
    fv = a.get("fair_value")
    return bool(fv and a.get("price") and a["quality_score"] >= STAGE1_MIN_QUALITY
                and a["price"] <= fv["high"])


def _by_margin(items):
    return sorted(items, key=lambda a: (a["margin_of_safety"] is None, -(a["margin_of_safety"] or 0)))


def select_shortlist(results, cap=SHORTLIST_CAP):
    return _by_margin([a for a in results if passes_stage1(a)])[:cap]


def select_for_news(results, limit=NEWS_LIMIT):
    return _by_margin([a for a in results
                       if a["verdict"] in NEWS_VERDICTS and a["margin_of_safety"] is not None])[:limit]


def enough(ok, total, min_ratio=0.5):
    """Refuse to publish if most tickers failed (e.g. rate-limited): better stale than wrong."""
    return total > 0 and ok / total >= min_ratio


def _call(fn, sym, retries=1, wait=2.0):
    for attempt in range(retries + 1):
        try:
            return fn(sym)
        except Exception:
            if attempt == retries:
                raise
            time.sleep(wait)


def run_scan(symbols, fetch_info, fetch_hist, cap=SHORTLIST_CAP, pause=0.0, wait=2.0, log=print):
    raws, results, failed = {}, {}, []
    for sym in symbols:
        try:
            raw = _call(fetch_info, sym, wait=wait)
            a = analyze(raw)
            a["stage"] = 1
            raws[sym], results[sym] = raw, a
        except Exception as e:
            failed.append(sym)
            log(f"skip {sym}: {e}")
        if pause:
            time.sleep(pause)

    shortlist = select_shortlist(list(results.values()), cap)
    for a in shortlist:
        sym = a["ticker"]
        try:
            raws[sym]["hist_pes"] = _call(fetch_hist, sym, wait=wait)
            full = analyze(raws[sym])
            full["stage"] = 2
            results[sym] = full
        except Exception as e:  # keep the stage-1 result
            log(f"stage2 skipped {sym}: {e}")
        if pause:
            time.sleep(pause)

    return {"scanned": len(symbols), "ok": len(raws), "failed": failed,
            "shortlist": len(shortlist), "results": list(results.values())}
