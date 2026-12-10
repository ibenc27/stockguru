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
    assert v["DEMO9"] == "ประเมินไม่ได้: วิธีขัดแย้งกัน"


def _good_raw():
    return dict(ticker="T", name="t", price=5, roe=0.2, net_margin=0.2, debt_to_equity=0.2, growth=0.1,
                fcf=1, data_date="x")


def test_wide_spread_is_flagged_never_opportunity():
    import app.analysis as an
    orig = an.fair_value_range
    try:
        an.fair_value_range = lambda raw: {"methods": {"a": 10, "b": 25, "c": 40}, "low": 10, "mid": 25, "high": 40}
        a = an.analyze(_good_raw())
        assert a["verdict"] == "ประเมินไม่ได้: วิธีขัดแย้งกัน" and a["margin_of_safety"] is None
        # 2.9x spread is still trusted (here price is far below value, quality perfect)
        an.fair_value_range = lambda raw: {"methods": {"a": 10, "b": 20, "c": 29}, "low": 10, "mid": 20, "high": 29}
        assert an.analyze(_good_raw())["verdict"] == "น่าสนใจ"
    finally:
        an.fair_value_range = orig


def _with_fv(fv, raw):
    import app.analysis as an
    orig = an.fair_value_range
    an.fair_value_range = lambda r: fv
    try:
        return an.analyze(raw)
    finally:
        an.fair_value_range = orig


def test_single_method_is_insufficient_data_not_expensive():
    # INTC/LITE case: one method, price far above it. Must NOT be called "expensive" with a huge %.
    a = _with_fv({"methods": {"a": 3.42}, "low": 3.42, "mid": 3.42, "high": 3.42}, dict(_good_raw(), price=54.67))
    assert a["verdict"] == "ข้อมูลไม่พอ" and a["margin_of_safety"] is None


def test_price_far_above_all_methods_is_not_fit():
    # TSLA case: two methods ~$16-21, price $352
    a = _with_fv({"methods": {"a": 16.26, "b": 21.39}, "low": 16.26, "mid": 18.8, "high": 21.39},
                 dict(_good_raw(), price=352.86))
    assert a["verdict"] == "สูตรไม่เหมาะกับหุ้นตัวนี้" and a["margin_of_safety"] is None
    assert "-" not in str(a["margin_of_safety"])   # no -1774%-style number anywhere
    # price only modestly above value is still a normal "expensive" verdict
    b = _with_fv({"methods": {"a": 90, "b": 110}, "low": 90, "mid": 100, "high": 110}, dict(_good_raw(), price=140))
    assert b["verdict"] == "แพงกว่ามูลค่า" and b["margin_of_safety"] == -0.4


def test_not_fit_takes_precedence_over_conflict():
    # CRWD case: wide spread AND price 5x the high end -> the more informative "not fit"
    a = _with_fv({"methods": {"a": 3.94, "b": 45.52}, "low": 3.94, "mid": 24.7, "high": 45.52},
                 dict(_good_raw(), price=241.23))
    assert a["verdict"] == "สูตรไม่เหมาะกับหุ้นตัวนี้"


def test_equivalent_shares_matches_price_units():
    from app.data import equivalent_shares
    # Berkshire-like: market cap is total company value in Class-B-equivalent terms
    sh = equivalent_shares({"marketCap": 1.2e12, "sharesOutstanding": 1.45e6}, 569.0)
    assert 2.0e9 < sh < 2.2e9                       # NOT the Class A count
    assert equivalent_shares({"sharesOutstanding": 5e8}, 100) == 5e8   # fallback
    assert equivalent_shares({"marketCap": 1e9}, None) is None


def test_pe_reversion_ignores_unit_mismatched_history():
    # per-class EPS vs price gives absurd P/Es like 0.01: must not be used
    assert pe_reversion(30, [0.01, 0.012, 0.015, 0.02]) is None


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("pass", n)
