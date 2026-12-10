"""News fetching (yfinance, free) and normalization to a flat list of dicts."""
from __future__ import annotations
import datetime as dt


def _iso(ts):
    if isinstance(ts, (int, float)):
        return dt.datetime.fromtimestamp(ts, dt.timezone.utc).date().isoformat()
    if isinstance(ts, str):
        return ts[:10]
    return None


def normalize_news(raw_items, limit=8):
    """Accepts both yfinance news shapes (flat and nested under 'content')."""
    out = []
    for n in raw_items or []:
        c = n.get("content") if isinstance(n.get("content"), dict) else n
        title = (c.get("title") or "").strip()
        if not title:
            continue
        url = ((c.get("canonicalUrl") or {}).get("url") if isinstance(c.get("canonicalUrl"), dict) else None) \
            or c.get("link") or ""
        src = ((c.get("provider") or {}).get("displayName") if isinstance(c.get("provider"), dict) else None) \
            or c.get("publisher")
        out.append({
            "title": title[:200],
            "source": src,
            "date": _iso(c.get("pubDate") or c.get("providerPublishTime")),
            "url": url if str(url).startswith(("http://", "https://")) else "",
            "summary": (c.get("summary") or "")[:300],
        })
        if len(out) >= limit:
            break
    return out


def fetch_news(sym, limit=8):
    import yfinance as yf
    return normalize_news(yf.Ticker(sym).news, limit)
