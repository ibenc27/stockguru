import math
from app.valuation import pe_reversion, dcf, graham_number, fair_value_range
from app.scoring import quality_score
from app.analysis import analyze
from app.data import load_demo


def test_pe_reversion():
    assert pe_reversion(5, [10, 20, 30]) == 100          # median 20 x 5
    assert pe_reversion(-1, [10, 20, 30]) is None        # loss-making
    assert pe_reversion(5, [10, 20]) is None             # < 3 years


def test_graham():
    assert math.isclose(graham_number(4, 25), math.sqrt(22.5 * 4 * 25))
    assert graham_number(4, -1) is None


def test_dcf_sane():
    v = dcf(1e9, 1e9, 0.05)           # $1/share FCF, 5% growth, 10% discount
    assert 10 < v < 25                 # roughly 12-17x FCF, not absurd
    assert dcf(-1, 1e9, 0.05) is None
    # growth cap: absurd growth should not explode the value
    assert dcf(1e9, 1e9, 5.0) == dcf(1e9, 1e9, 0.15)


def test_range_ordering():
    for raw in load_demo():
        fv = fair_value_range(raw)
        if fv:
            assert fv["low"] <= fv["mid"] <= fv["high"]


def test_loss_maker_has_no_value():
    raw = [r for r in load_demo() if r["ticker"] == "DEMO7"][0]
    a = analyze(raw)
    assert a["verdict"] == "ข้อมูลไม่พอ" and a["fair_value"] is None


def test_quality_bounds():
    for raw in load_demo():
        s, _, _ = quality_score(raw)
        assert 0 <= s <= 100


def test_verdicts_demo():
    v = {r["ticker"]: analyze(r)["verdict"] for r in load_demo()}
    print(v)
    assert v["DEMO5"] != "น่าสนใจ"      # low quality must never be flagged
    assert v["DEMO7"] == "ข้อมูลไม่พอ"
    assert "น่าสนใจ" in v.values()


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("pass", n)
