from __future__ import annotations
import json
import pathlib
import sqlite3
import datetime as dt

DB_PATH = pathlib.Path(__file__).resolve().parent.parent / "data" / "stocks.db"


def _conn():
    c = sqlite3.connect(DB_PATH)
    c.execute("CREATE TABLE IF NOT EXISTS results (ticker TEXT PRIMARY KEY, updated_at TEXT, payload TEXT)")
    return c


def save(result):
    with _conn() as c:
        c.execute(
            "INSERT OR REPLACE INTO results VALUES (?,?,?)",
            (result["ticker"], dt.datetime.now().isoformat(timespec="seconds"), json.dumps(result, ensure_ascii=False)),
        )


def load_all():
    with _conn() as c:
        return [json.loads(r[0]) for r in c.execute("SELECT payload FROM results")]


def load_one(ticker):
    with _conn() as c:
        r = c.execute("SELECT payload FROM results WHERE ticker=?", (ticker.upper(),)).fetchone()
    return json.loads(r[0]) if r else None


def clear():
    with _conn() as c:
        c.execute("DELETE FROM results")
