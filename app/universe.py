"""Which stocks to scan: S&P 500 (live list from Wikipedia) with a small fallback, plus the user's watchlist."""
from __future__ import annotations
import io
import os
import re

from .data import ROOT, load_universe

URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
UA = "stockguru/1.0 (personal research project)"
TICKER_RE = re.compile(r"^[A-Z0-9][A-Z0-9.\-]{0,9}$")


def parse_sp500_table(html, min_size=400):
    """First table -> [{symbol, name, sector}]; BRK.B -> BRK-B (Yahoo style)."""
    import pandas as pd
    df = pd.read_html(io.StringIO(html))[0]
    rows = []
    for _, r in df.iterrows():
        sym = str(r["Symbol"]).strip().upper().replace(".", "-")
        if sym and sym != "NAN":
            rows.append({"symbol": sym,
                         "name": str(r["Security"]).strip() if "Security" in df.columns else None,
                         "sector": str(r["GICS Sector"]).strip() if "GICS Sector" in df.columns else None})
    if len(rows) < min_size:
        raise ValueError(f"รายชื่อสั้นผิดปกติ ({len(rows)} ตัว)")
    return rows


def parse_sp500(html, min_size=400):
    return [r["symbol"] for r in parse_sp500_table(html, min_size)]


def sp500_live():
    import requests
    r = requests.get(URL, headers={"User-Agent": UA}, timeout=30)
    r.raise_for_status()
    return parse_sp500_table(r.text)


def get_universe(small=False, log=print):
    """Return (symbols, label, info) where info = {symbol: {name, sector}}."""
    if small:
        return load_universe(), "รายชื่อเล็ก (ทดสอบ)", {}
    try:
        rows = sp500_live()
        return [r["symbol"] for r in rows], "S&P 500", {r["symbol"]: r for r in rows}
    except Exception as e:
        log(f"ไม่ได้รายชื่อ S&P 500 ใช้รายชื่อสำรองแทน: {e}")
        return load_universe(), "รายชื่อสำรอง (ดึง S&P 500 ไม่ได้)", {}


def parse_tickers(text):
    """'AVGO, tsla  BRK.B' -> ['AVGO', 'TSLA', 'BRK-B']; invalid entries are ignored."""
    out = []
    for t in re.split(r"[\s,;]+", text or ""):
        t = t.strip().upper().replace(".", "-")
        if t and TICKER_RE.match(t) and t not in out:
            out.append(t)
    return out


def load_watchlist():
    """data/watchlist.txt (one per line, # comments) + EXTRA_TICKERS env (comma separated)."""
    path = ROOT / "data" / "watchlist.txt"
    lines = []
    if path.exists():
        for line in path.read_text().splitlines():
            lines.append(line.split("#", 1)[0])
    merged = parse_tickers(" ".join(lines) + " " + os.environ.get("EXTRA_TICKERS", ""))
    return merged
