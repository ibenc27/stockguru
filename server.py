import json
import pathlib

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import db
from app.data import ROOT

STATIC = pathlib.Path(__file__).parent / "static"
app = FastAPI(title="StockGuru")


@app.get("/api/all")
def all_items():
    rows = sorted(db.load_all(), key=lambda r: r.get("order", 0))
    meta_path = ROOT / "data" / "meta.json"
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else None
    return {"meta": meta, "items": rows}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/", StaticFiles(directory=STATIC), name="static")
