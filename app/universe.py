"""Which stocks to scan: S&P 500 (live list from Wikipedia), with a small fallback list."""
from __future__ import annotations
import io

from .data import load_universe

URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
UA = "stockguru/1.0 (personal research project)"


def parse_sp500(html, min_size=400):
    """Pull the 'Symbol' column from the first table; BRK.B -> BRK-B (Yahoo style)."""
    import pandas as pd
    df = pd.read_html(io.StringIO(html))[0]
    syms = [str(s).strip().upper().replace(".", "-") for s in df["Symbol"] if str(s).strip()]
    if len(syms) < min_size:
        raise ValueError(f"รายชื่อสั้นผิดปกติ ({len(syms)} ตัว)")
    return syms


def sp500_live():
    import requests
    r = requests.get(URL, headers={"User-Agent": UA}, timeout=30)
    r.raise_for_status()
    return parse_sp500(r.text)


def get_universe(small=False, log=print):
    """Return (symbols, label)."""
    if small:
        return load_universe(), "รายชื่อเล็ก (ทดสอบ)"
    try:
        return sp500_live(), "S&P 500"
    except Exception as e:
        log(f"ไม่ได้รายชื่อ S&P 500 ใช้รายชื่อสำรองแทน: {e}")
        return load_universe(), "รายชื่อสำรอง (ดึง S&P 500 ไม่ได้)"
