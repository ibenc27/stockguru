"""Combine valuation + quality into an opportunity verdict and a plain-language summary."""
from __future__ import annotations
from .valuation import fair_value_range
from .scoring import quality_score

MIN_QUALITY = 60
MIN_MARGIN_OF_SAFETY = 0.15


def analyze(raw):
    price = raw.get("price")
    fv = fair_value_range(raw)
    score, good, bad = quality_score(raw)

    mos = None
    if fv and price and fv["mid"] > 0:
        mos = round((fv["mid"] - price) / fv["mid"], 3)

    agree = 0
    if fv and price:
        agree = sum(1 for v in fv["methods"].values() if v > price)
    n_methods = len(fv["methods"]) if fv else 0

    if fv is None or mos is None:
        verdict = "ข้อมูลไม่พอ"
    elif (n_methods >= 2 and score >= MIN_QUALITY
          and mos >= MIN_MARGIN_OF_SAFETY and agree >= n_methods - 1):
        verdict = "น่าสนใจ"
    elif mos < -0.15:
        verdict = "แพงกว่ามูลค่า"
    elif score < MIN_QUALITY:
        verdict = "คุณภาพไม่ถึงเกณฑ์"
    else:
        verdict = "ราคาใกล้เคียงมูลค่า"

    return {
        "ticker": raw["ticker"],
        "name": raw.get("name"),
        "sector": raw.get("sector"),
        "price": price,
        "fair_value": fv,
        "margin_of_safety": mos,
        "quality_score": score,
        "good": good,
        "bad": bad,
        "methods_above_price": agree,
        "verdict": verdict,
        "summary": summarize(raw, fv, mos, score, good, bad, verdict, agree),
        "data_date": raw.get("data_date"),
    }


def summarize(raw, fv, mos, score, good, bad, verdict, agree):
    t = raw["ticker"]
    if fv is None or mos is None:
        return f"{t}: ข้อมูลไม่พอสำหรับประเมินมูลค่า (อาจเป็นบริษัทที่ยังขาดทุนหรือข้อมูลงบไม่ครบ)"
    price = raw["price"]
    parts = [
        f"{t} ราคา ${price:,.2f} เทียบมูลค่าประเมิน ${fv['low']:,.0f}-${fv['high']:,.0f} "
        f"(กลาง ${fv['mid']:,.0f}) "
    ]
    if mos >= 0:
        parts.append(f"ต่ำกว่ามูลค่ากลางราว {mos * 100:.0f}%. ")
    else:
        parts.append(f"สูงกว่ามูลค่ากลางราว {abs(mos) * 100:.0f}%. ")
    parts.append(f"คะแนนคุณภาพ {score}/100")
    if good:
        parts.append(" จุดแข็ง: " + ", ".join(good[:3]))
    if bad:
        parts.append(" ข้อควรระวัง: " + ", ".join(bad[:3]))
    parts.append(f". วิธีประเมิน {agree} จาก {len(fv['methods'])} วิธีให้ค่าสูงกว่าราคาตลาด")
    parts.append(". ตัวเลขนี้เป็นการประมาณ ไม่ใช่คำแนะนำซื้อขาย")
    return "".join(parts)
