"""Quality score 0-100 plus plain-language reasons (Thai)."""
from __future__ import annotations


def _pct(x):
    return f"{x * 100:.1f}%"


def quality_score(raw):
    score, good, bad = 0, [], []

    roe = raw.get("roe")
    if roe is not None:
        if roe >= 0.15: score += 25; good.append(f"ROE สูง {_pct(roe)}")
        elif roe >= 0.10: score += 15; good.append(f"ROE ดี {_pct(roe)}")
        elif roe >= 0.05: score += 5
        else: bad.append(f"ROE ต่ำ {_pct(roe)}")

    margin = raw.get("net_margin")
    if margin is not None:
        if margin >= 0.15: score += 20; good.append(f"อัตรากำไรสุทธิสูง {_pct(margin)}")
        elif margin >= 0.08: score += 12; good.append(f"อัตรากำไรสุทธิโอเค {_pct(margin)}")
        elif margin >= 0.03: score += 5
        else: bad.append(f"อัตรากำไรสุทธิบาง {_pct(margin)}")

    de = raw.get("debt_to_equity")  # ratio, e.g. 0.8 = 80%
    if de is not None:
        if de <= 0.5: score += 20; good.append(f"หนี้ต่ำ (D/E {de:.2f})")
        elif de <= 1.0: score += 14; good.append(f"หนี้ปานกลาง (D/E {de:.2f})")
        elif de <= 2.0: score += 6
        else: bad.append(f"หนี้สูง (D/E {de:.2f})")

    g = raw.get("growth")
    if g is not None:
        if g >= 0.10: score += 20; good.append(f"รายได้โต {_pct(g)}")
        elif g >= 0.03: score += 12; good.append(f"รายได้โตช้า ๆ {_pct(g)}")
        elif g > 0: score += 5
        else: bad.append(f"รายได้หดตัว {_pct(g)}")

    fcf = raw.get("fcf")
    if fcf is not None:
        if fcf > 0: score += 15; good.append("มีกระแสเงินสดอิสระเป็นบวก")
        else: bad.append("กระแสเงินสดอิสระติดลบ")

    return score, good, bad
