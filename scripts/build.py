"""Build index.html from src/template.html with the draw data baked in,
so the app works offline and anywhere it's hosted."""
import datetime as dt
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
data = json.loads((ROOT / "data" / "draws.json").read_text())
raw = {g: ";".join(rows) for g, rows in data["draws"].items()}
updated = dt.date.fromisoformat(data["updated"]).strftime("%b %-d, %Y")
html = (ROOT / "src" / "template.html").read_text()
html = html.replace("__JACKPOTS__", json.dumps(data.get("jackpots", {}))).replace("__DATA__", json.dumps(raw)).replace("__UPDATED__", updated)
(ROOT / "index.html").write_text(html)
print(f"index.html built ({len(html):,} bytes, data from {updated})")
