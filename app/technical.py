"""Weekly EMA89 / EMA200 and 52-week range.

"Reached" = the current price is at or below an EMA (within TOLERANCE above it),
i.e. a pullback to the moving average, not a stock still far above it.
All numbers come from weekly bars; the last bar is the week in progress, so its
close is the latest price (same as a live weekly chart).
"""
from __future__ import annotations

EMA_FAST = 89
EMA_SLOW = 200
TOLERANCE = 0.03          # count as "reached" when price <= EMA * (1 + 3%)
WEEKS_52 = 52


def ema(series, span):
    """Standard EMA (alpha = 2/(span+1), seeded with the first value) - matches charting tools."""
    return series.ewm(span=span, adjust=False).mean()


def analyze_weekly(sym, df, name=None, sector=None, tolerance=TOLERANCE):
    """Return a result dict, or None if there is not enough weekly history."""
    cols = ["High", "Low", "Close"]
    if df is None or any(c not in df.columns for c in cols):
        return None
    d = df[cols].dropna()
    d = d[~d.index.duplicated(keep="last")]
    if len(d) < EMA_FAST:
        return None

    close = d["Close"].astype(float)
    price = float(close.iloc[-1])
    e89 = float(ema(close, EMA_FAST).iloc[-1])
    e200 = float(ema(close, EMA_SLOW).iloc[-1]) if len(d) >= EMA_SLOW else None

    w = d.iloc[-WEEKS_52:]
    low52, high52 = float(w["Low"].min()), float(w["High"].max())

    reached = []
    if price <= e89 * (1 + tolerance):
        reached.append("EMA89")
    if e200 is not None and price <= e200 * (1 + tolerance):
        reached.append("EMA200")

    return {
        "ticker": sym,
        "name": name,
        "sector": sector,
        "price": round(price, 2),
        "ema89": round(e89, 2),
        "ema200": round(e200, 2) if e200 is not None else None,
        "d89": round(price / e89 - 1, 4),
        "d200": round(price / e200 - 1, 4) if e200 is not None else None,
        "low52": round(low52, 2),
        "high52": round(high52, 2),
        "from_low": round(price / low52 - 1, 4) if low52 > 0 else None,
        "from_high": round(price / high52 - 1, 4) if high52 > 0 else None,
        "reached": reached,
        "weeks": int(len(d)),
        "last_bar": str(d.index[-1])[:10],
    }


def sort_key(a):
    """Both EMAs first, then EMA200, then EMA89, then watch-only; closest to the EMA first inside a group."""
    r = a["reached"]
    if "EMA89" in r and "EMA200" in r:
        group, dist = 0, abs(a["d200"])
    elif "EMA200" in r:
        group, dist = 1, abs(a["d200"])
    elif "EMA89" in r:
        group, dist = 2, abs(a["d89"])
    else:
        group, dist = 3, min(abs(a["d89"]), abs(a["d200"]) if a["d200"] is not None else 9)
    return (group, dist)
