import numpy as np
import pandas as pd

from app.technical import ema, analyze_weekly, sort_key
from app import scan
from app.universe import parse_sp500_table, parse_tickers


def frame(close, weeks=None):
    c = np.asarray(close, dtype=float)
    idx = pd.date_range(end="2026-12-07", periods=len(c), freq="W-MON")
    return pd.DataFrame({"High": c * 1.01, "Low": c * 0.99, "Close": c}, index=idx)


T = np.arange(300)
UP = 50 * 1.01 ** T            # steady rise: price far above both EMAs
DOWN = 200 * 0.99 ** T         # steady decline: price below both EMAs


def test_ema_matches_hand_calculation():
    # span=3 -> alpha=0.5: 1, 1.5, 2.25, 3.125
    out = ema(pd.Series([1.0, 2.0, 3.0, 4.0]), 3).tolist()
    assert np.allclose(out, [1, 1.5, 2.25, 3.125])
    assert np.allclose(ema(pd.Series([5.0] * 20), 89), 5.0)        # constant stays constant


def test_uptrend_is_not_reached_and_downtrend_reaches_both():
    up = analyze_weekly("UP", frame(UP))
    dn = analyze_weekly("DN", frame(DOWN))
    assert up["reached"] == [] and up["d89"] > 0.2 and up["d200"] > 0.2
    assert dn["reached"] == ["EMA89", "EMA200"] and dn["d89"] < 0 and dn["d200"] < 0


def test_52_week_range_uses_only_last_52_bars():
    close = np.concatenate([np.full(100, 500.0), np.linspace(100, 150, 52)])   # old spike must be ignored
    a = analyze_weekly("X", frame(close))
    assert a["high52"] == round(150 * 1.01, 2) and a["low52"] == round(100 * 0.99, 2)
    assert a["price"] == 150.0 and a["weeks"] == 152


def test_short_history_rules():
    assert analyze_weekly("NEW", frame(UP[:60])) is None                 # < 89 weeks: no EMA89
    mid = analyze_weekly("MID", frame(DOWN[:150]))                        # 89..199 weeks: EMA200 unavailable
    assert mid["ema200"] is None and mid["d200"] is None and mid["reached"] == ["EMA89"]


def test_tolerance_boundary():
    base = frame(np.full(120, 100.0))                                     # EMA89 = 100 exactly
    for price, expect in [(102.9, True), (103.1, False)]:
        d = base.copy(); d.iloc[-1, d.columns.get_loc("Close")] = price
        assert ("EMA89" in analyze_weekly("B", d)["reached"]) is expect


def test_missing_columns_or_none():
    assert analyze_weekly("N", None) is None
    assert analyze_weekly("N", pd.DataFrame({"Close": [1.0] * 100})) is None


def test_sort_order_both_then_ema200_then_ema89_then_watch():
    mk = lambda r, d89, d200: {"reached": r, "d89": d89, "d200": d200}
    items = [mk([], 0.5, 0.6), mk(["EMA89"], -0.01, 0.2), mk(["EMA200"], 0.1, -0.02),
             mk(["EMA89", "EMA200"], -0.1, -0.05), mk(["EMA89", "EMA200"], -0.02, -0.01)]
    out = sorted(items, key=sort_key)
    assert [i["reached"] for i in out] == [["EMA89", "EMA200"], ["EMA89", "EMA200"], ["EMA200"], ["EMA89"], []]
    assert out[0]["d200"] == -0.01                                        # closest to the EMA first


# ---- scan over a fake bulk download (yfinance MultiIndex layout) ----
def fake_download(batch):
    data = {"DN": frame(DOWN), "UP": frame(UP), "WUP": frame(UP), "SHORT": frame(UP[:50])}
    return pd.concat({s: data[s] for s in batch if s in data}, axis=1) if any(s in data for s in batch) else pd.DataFrame()


def test_scan_keeps_hits_and_watchlist_only():
    out = scan.run_scan(["DN", "UP", "SHORT", "GONE"], watch=["WUP", "NOPE"], downloader=fake_download,
                        names={"DN": {"name": "Down Co", "sector": "Tech"}}, pause=0)
    by = {a["ticker"]: a for a in out["results"]}
    assert set(by) == {"DN", "WUP"}                       # UP not reached -> not shown; WUP watched -> shown
    assert by["DN"]["hit"] and by["DN"]["name"] == "Down Co" and not by["DN"]["watch"]
    assert by["WUP"]["watch"] and not by["WUP"]["hit"] and by["WUP"]["reached"] == []
    assert out["ok"] == 3 and out["scanned"] == 6         # DN, UP, WUP analysable; SHORT too short; GONE/NOPE absent
    assert out["watch_missing"] == ["NOPE"] and out["hits"] == 1
    assert [a["order"] for a in out["results"]] == [0, 1] and out["results"][0]["ticker"] == "DN"


def test_scan_batches_and_retries_failed_batch():
    calls = []
    def flaky(batch):
        calls.append(list(batch))
        if len(calls) == 1: raise RuntimeError("429")
        return fake_download(batch)
    out = scan.run_scan(["DN", "UP"], downloader=flaky, batch=1, pause=0, wait=0, log=lambda *a: None)
    assert len(calls) == 3 and calls[0] == calls[1] == ["DN"]             # first batch retried, then UP
    assert out["hits"] == 1


def test_scan_survives_a_batch_that_keeps_failing():
    def dead(batch): raise RuntimeError("down")
    out = scan.run_scan(["A", "B"], downloader=dead, pause=0, wait=0, log=lambda *a: None)
    assert out["ok"] == 0 and out["results"] == []


def test_split_download_single_ticker_flat_frame():
    f = frame(UP)
    assert list(scan.split_download(f, ["ONE"])) == ["ONE"]
    assert scan.split_download(f, ["A", "B"]) == {}                       # ambiguous flat frame is not guessed at


def test_news_selection():
    r = [{"ticker": f"H{i}", "hit": True, "watch": False} for i in range(20)] + \
        [{"ticker": f"W{i}", "hit": False, "watch": True} for i in range(12)]
    sel = scan.select_for_news(r)
    assert len(sel) == 25 and sel[0]["ticker"] == "H0" and sum(1 for a in sel if a["watch"]) == 10


# ---- universe helpers ----
TABLE = """<table><tr><th>Symbol</th><th>Security</th><th>GICS Sector</th></tr>
<tr><td>AAPL</td><td>Apple Inc.</td><td>Information Technology</td></tr>
<tr><td>BRK.B</td><td>Berkshire Hathaway</td><td>Financials</td></tr></table>"""


def test_parse_sp500_table_names_and_dash():
    rows = parse_sp500_table(TABLE, min_size=2)
    assert rows[1] == {"symbol": "BRK-B", "name": "Berkshire Hathaway", "sector": "Financials"}


def test_parse_tickers_cleans_and_dedupes():
    assert parse_tickers("avgo, TSLA  brk.b;AVGO ../etc") == ["AVGO", "TSLA", "BRK-B"]
    assert parse_tickers("") == [] and parse_tickers(None) == []


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("pass", n)
