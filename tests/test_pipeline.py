import app.pipeline as pl
from app.universe import parse_sp500

TABLE = """<table><tr><th>Symbol</th><th>Security</th></tr>
<tr><td>AAPL</td><td>Apple</td></tr><tr><td>BRK.B</td><td>Berkshire</td></tr>
<tr><td>BF.B</td><td>Brown-Forman</td></tr></table>"""


def raw(t, price, eps=5, bvps=30, fcf=2e9, shares=1e9, roe=0.2, nm=0.15, de=0.4, growth=0.08, pes=None):
    return dict(ticker=t, name=t, price=price, eps=eps, bvps=bvps, fcf=fcf, shares=shares, roe=roe,
                net_margin=nm, debt_to_equity=de, growth=growth, hist_pes=pes or [], data_date="x")


DATA = {
    "CHEAP": raw("CHEAP", 40),                                   # good quality, cheap -> shortlist
    "FAIR": raw("FAIR", 55),                                     # good quality, below one method -> shortlist
    "PRICEY": raw("PRICEY", 900),                                # above every method -> dropped at stage 1
    "JUNK": raw("JUNK", 10, roe=-0.1, nm=-0.05, de=3, growth=-0.2, fcf=-1e8),  # low quality -> dropped
}


def test_parse_sp500_dot_to_dash():
    assert parse_sp500(TABLE, min_size=3) == ["AAPL", "BRK-B", "BF-B"]
    try:
        parse_sp500(TABLE, min_size=400); assert False
    except ValueError:
        pass


def test_funnel_runs_stage2_only_for_shortlist():
    hist_calls = []
    def fi(s): return dict(DATA[s], hist_pes=[])
    def fh(s): hist_calls.append(s); return [20, 21, 19, 22]
    out = pl.run_scan(list(DATA), fi, fh)
    by = {a["ticker"]: a for a in out["results"]}
    assert set(hist_calls) == {"CHEAP", "FAIR"}          # PRICEY / JUNK never get the expensive call
    assert by["CHEAP"]["stage"] == 2 and by["PRICEY"]["stage"] == 1 and by["JUNK"]["stage"] == 1
    assert out["ok"] == 4 and out["shortlist"] == 2 and out["failed"] == []
    assert "P/E เทียบค่าเฉลี่ยย้อนหลัง" in by["CHEAP"]["fair_value"]["methods"]   # stage 2 added P/E method


def test_failures_are_skipped_and_retried():
    attempts = {}
    def fi(s):
        attempts[s] = attempts.get(s, 0) + 1
        if s == "FLAKY" and attempts[s] == 1: raise RuntimeError("429")
        if s == "DEAD": raise RuntimeError("gone")
        return dict(DATA["CHEAP"], ticker=s)
    out = pl.run_scan(["FLAKY", "DEAD", "OK"], fi, lambda s: [], wait=0, log=lambda *a: None)
    assert attempts["FLAKY"] == 2                          # retried once, then succeeded
    assert out["failed"] == ["DEAD"] and out["ok"] == 2


def test_stage2_failure_keeps_stage1_result():
    def fh(s): raise RuntimeError("no history")
    out = pl.run_scan(["CHEAP"], lambda s: dict(DATA[s]), fh, wait=0, log=lambda *a: None)
    assert out["results"][0]["stage"] == 1 and out["results"][0]["fair_value"]


def test_enough_guard_blocks_mostly_failed_runs():
    assert pl.enough(450, 500) and not pl.enough(100, 500) and not pl.enough(0, 0)


def test_news_selection_limit_and_order():
    fake = [{"ticker": f"T{i}", "verdict": "น่าสนใจ", "margin_of_safety": i / 100} for i in range(30)]
    fake += [{"ticker": "X", "verdict": "แพงกว่ามูลค่า", "margin_of_safety": 0.9},
             {"ticker": "Y", "verdict": "น่าสนใจ", "margin_of_safety": None}]
    sel = pl.select_for_news(fake, limit=5)
    assert [a["ticker"] for a in sel] == ["T29", "T28", "T27", "T26", "T25"]


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("pass", n)
