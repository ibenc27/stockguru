"""Fair-value estimates. Each method returns a per-share value or None.

The point is a *range* from several independent methods, not one magic number.
"""
from __future__ import annotations
import math
import statistics


def pe_reversion(eps, hist_pes):
    """EPS x median of the company's own historical P/E (needs >= 3 years)."""
    if not eps or eps <= 0:
        return None
    pes = [p for p in (hist_pes or []) if p and 3 < p < 80]  # <3 usually = unit mismatch
    if len(pes) < 3:
        return None
    return eps * statistics.median(pes)


def dcf(fcf, shares, growth, discount=0.10, terminal=0.025, years=10):
    """Simple 10-year DCF. Growth is capped and fades linearly to terminal."""
    if not fcf or fcf <= 0 or not shares or shares <= 0:
        return None
    g0 = min(max(growth if growth is not None else 0.05, 0.0), 0.15)
    cash, pv = fcf, 0.0
    for y in range(1, years + 1):
        g = g0 + (terminal - g0) * (y - 1) / (years - 1)
        cash *= 1 + g
        pv += cash / (1 + discount) ** y
    tv = cash * (1 + terminal) / (discount - terminal)
    pv += tv / (1 + discount) ** years
    return pv / shares


def graham_number(eps, bvps):
    """sqrt(22.5 x EPS x book value per share) - a conservative cap-style anchor."""
    if not eps or not bvps or eps <= 0 or bvps <= 0:
        return None
    return math.sqrt(22.5 * eps * bvps)


def fair_value_range(raw):
    """Return dict(methods, low, mid, high) or None if nothing computable."""
    methods = {
        "P/E เทียบค่าเฉลี่ยย้อนหลัง": pe_reversion(raw.get("eps"), raw.get("hist_pes")),
        "DCF (กระแสเงินสดอิสระ)": dcf(raw.get("fcf"), raw.get("shares"), raw.get("growth")),
        "Graham Number": graham_number(raw.get("eps"), raw.get("bvps")),
    }
    methods = {k: round(v, 2) for k, v in methods.items() if v and v > 0}
    if not methods:
        return None
    vals = list(methods.values())
    return {
        "methods": methods,
        "low": round(min(vals), 2),
        "mid": round(statistics.median(vals), 2),
        "high": round(max(vals), 2),
    }
