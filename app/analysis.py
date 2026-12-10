"""Combine valuation + quality into an opportunity verdict and a plain-language summary.

Verdict precedence (first match wins):
  1. fewer than 2 valuation methods      -> ข้อมูลไม่พอ         (one method is not a range)
  2. price > 3x the highest method value -> สูตรไม่เหมาะกับหุ้นตัวนี้ (growth / turnaround names)
  3. methods disagree by more than 3x    -> ประเมินไม่ได้: วิธีขัดแย้งกัน
  4. otherwise the normal opportunity / expensive / quality / fair-price rules.
Cases 1-3 never show a margin of safety and never count as an opportunity.
"""
from __future__ import annotations
from .valuation import fair_value_range
from .scoring import quality_score

MIN_QUALITY = 60
MIN_MARGIN_OF_SAFETY = 0.15
MAX_METHOD_SPREAD = 3.0      # highest/lowest method value above this = methods conflict
MAX_PRICE_OVER_VALUE = 3.0   # price above this multiple of the highest value = formulas do not fit

V_NODATA = "ข้อมูลไม่พอ"
V_NOFIT = "สูตรไม่เหมาะกับหุ้นตัวนี้"
V_CONFLICT = "ประเมินไม่ได้: วิธีขัดแย้งกัน"


def analyze(raw):
    price = raw.get("price")
    fv = fair_value_range(raw)
    score, good, bad = quality_score(raw)
    n_methods = len(fv["methods"]) if fv else 0

    status = None
    if n_methods < 2 or not price:
        status = V_NODATA
    elif price > fv["high"] * MAX_PRICE_OVER_VALUE:
        status = V_NOFIT
    elif fv["low"] > 0 and fv["high"] / fv["low"] > MAX_METHOD_SPREAD:
        status = V_CONFLICT

    mos, agree = None, 0
    if status is None:
        mos = round((fv["mid"] - price) / fv["mid"], 3)
        agree = sum(1 for v in fv["methods"].values() if v > price)

    if status:
        verdict = status
    elif score >= MIN_QUALITY and mos >= MIN_MARGIN_OF_SAFETY and agree >= n_methods - 1:
        verdict = "น่าสนใจ"
    elif mos < -0.15:
        verdict = "แพงกว่ามูลค่า"
    elif score < MIN_QUALITY:
        verdict = "คุณภาพไม่ถึงเกณฑ์"
    else:
        verdict = "ราคาใกล้เคียงมูลค่า"

    if status:
        summary = status_summary(raw["ticker"], status, price, fv)
    else:
        summary = summarize(raw, fv, mos, score, good, bad, verdict, agree)

    return {
        "ticker": raw["ticker"],
        "name": raw.get("name"),
        "sector": raw.get("sector"),
        "price": price,
        "fair_value": fv,
        "margin_of_safety": mos,
        "quality_score": score,
        "inputs": {"eps": raw.get("eps"), "bvps": raw.get("bvps"), "fcf": raw.get("fcf"),
                   "shares": raw.get("shares")},
        "good": good,
        "bad": bad,
        "methods_above_price": agree,
        "verdict": verdict,
        "summary": summary,
        "data_date": raw.get("data_date"),
    }


def status_summary(t, status, price, fv):
    tail = " ตัวเลขนี้ไม่ใช่คำแนะนำซื้อขาย"
    if status == V_NODATA:
        return (f"{t}: ประเมินมูลค่าได้ไม่ถึง 2 วิธี (มักเกิดจากกำไรหรือกระแสเงินสดติดลบ หรือข้อมูลงบไม่ครบ) "
                "จึงยังไม่ตัดสินว่าถูกหรือแพง" + tail)
    if status == V_NOFIT:
        return (f"{t}: ราคา ${price:,.0f} สูงกว่าช่วงมูลค่าที่สูตรให้ (${fv['low']:,.0f}-${fv['high']:,.0f}) เกิน 3 เท่า "
                "สูตรนี้ออกแบบสำหรับบริษัทกำไรสม่ำเสมอ ไม่เหมาะกับหุ้นที่ราคาอิงการเติบโตในอนาคต "
                "หรือกำลังฟื้นตัว จึงไม่ตัดสินว่าถูกหรือแพง" + tail)
    return (f"{t}: วิธีประเมินให้ค่าต่างกันมาก (${fv['low']:,.0f} ถึง ${fv['high']:,.0f}) "
            "จึงไม่ใช้ตัดสินว่าถูกหรือแพง อาจเกิดจากข้อมูลงบผิดหน่วย บริษัทมีหุ้นหลายคลาส "
            "หรือกำไรผันผวนมาก ควรตรวจสอบเองก่อน" + tail)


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
