"""Build a static, self-contained site (data embedded) for GitHub Pages / any static host.

    python tools/build_site.py site/            # real data (after: python update.py)
    python tools/build_site.py site/ --demo     # label as demo data
"""
import datetime as dt
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from app import db  # noqa: E402

out_dir = pathlib.Path(sys.argv[1])
demo = "--demo" in sys.argv
root = pathlib.Path(__file__).resolve().parent.parent

rows = db.load_all()
if not rows:
    sys.exit("ไม่มีข้อมูลในฐานข้อมูล: รัน update.py ก่อน")
rows.sort(key=lambda r: (r["margin_of_safety"] is None, -(r["margin_of_safety"] or 0)))

html = (root / "static" / "index.html").read_text()
html = html.replace('<link rel="manifest" href="/manifest.json">', '<link rel="manifest" href="manifest.json">')
html = html.replace('<link rel="icon" href="/icon.svg">', '<link rel="icon" href="icon.svg">')
html = html.replace('navigator.serviceWorker.register("/sw.js")', 'navigator.serviceWorker.register("sw.js")')

# replace the API fetch with embedded data
old = html[html.index('    const res = await fetch('):html.index('    let items=j.items||[];')]
new = '''    const ALL = DATA.slice();
    const ops = ALL.filter(r=>r.verdict==="น่าสนใจ");
    const j = tab==="ops" ? {count:ops.length,total:ALL.length,items:ops} : {items:ALL};
'''
html = html.replace(old, new)
meta_path = root / "data" / "meta.json"
meta = json.loads(meta_path.read_text()) if meta_path.exists() else None
html = html.replace('<script>\nconst $', '<script>\nwindow.META = ' + json.dumps(meta, ensure_ascii=False) + ';\nconst DATA = ' + json.dumps(rows, ensure_ascii=False) + ';\nconst $', 1)

now = dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).strftime("%Y-%m-%d %H:%M")
if demo:
    html = html.replace('<footer>', '<footer><b>ข้อมูลและข่าวสมมติเพื่อดูหน้าตาเท่านั้น</b> ไม่ใช่หุ้นจริง<br>', 1)
    html = html.replace('class="sub" id="sub">กำลังโหลด...', 'class="sub" id="sub">โหมดสาธิต')
else:
    html = html.replace('<footer>', f'<footer>อัปเดตล่าสุด {now} (เวลาไทย)<br>', 1)

out_dir.mkdir(parents=True, exist_ok=True)
(out_dir / "index.html").write_text(html)
for f in ("manifest.json", "icon.svg", "sw.js"):
    (out_dir / f).write_text((root / "static" / f).read_text())
print(f"built {out_dir}/index.html with {len(rows)} stocks")
