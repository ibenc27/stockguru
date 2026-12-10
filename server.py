import pathlib

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import db

STATIC = pathlib.Path(__file__).parent / "static"
app = FastAPI(title="StockGuru")


@app.get("/api/opportunities")
def opportunities():
    rows = db.load_all()
    ops = [r for r in rows if r["verdict"] == "น่าสนใจ"]
    ops.sort(key=lambda r: r["margin_of_safety"], reverse=True)
    return {"count": len(ops), "total": len(rows), "items": ops}


@app.get("/api/stocks")
def stocks():
    rows = db.load_all()
    rows.sort(key=lambda r: (r["margin_of_safety"] is None, -(r["margin_of_safety"] or 0)))
    return {"items": rows}


@app.get("/api/stock/{ticker}")
def stock(ticker: str):
    r = db.load_one(ticker)
    if not r:
        raise HTTPException(404, "ไม่พบหุ้นนี้ในระบบ")
    return r


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/", StaticFiles(directory=STATIC), name="static")
