"""Pull the latest official draws from New York State Open Data (data.ny.gov)
and merge them into data/draws.json. Run weekly by GitHub Actions."""
import datetime as dt
import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "draws.json"

# dataset id, count of main numbers, has a special ball
GAMES = {
    "pb": ("d6yy-54nr", 5, True),     # Powerball: winning_numbers holds 5 + Powerball
    "mm": ("5xaw-6ayf", 5, True),     # Mega Millions: 5 numbers + mega_ball field
    "lotto": ("6nbc-h7bj", 6, False), # NY Lotto: 6 numbers (+ bonus, not used)
}
KEEP_DAYS = 400


def fetch(dataset):
    url = (f"https://data.ny.gov/resource/{dataset}.json"
           "?$order=draw_date%20DESC&$limit=250")
    req = urllib.request.Request(url, headers={"User-Agent": "lucky-numbers-updater"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def to_row(rec, k, special):
    nums = re.findall(r"\d+", str(rec.get("winning_numbers", "")))
    if special and len(nums) == k:
        key = next((x for x in rec if re.search(r"mega|ball", x, re.I)), None)
        if key:
            nums.append(rec[key])
    need = k + (1 if special else 0)
    date = str(rec.get("draw_date", ""))[:10]
    if len(nums) < need or not re.match(r"\d{4}-\d{2}-\d{2}$", date):
        return None
    return date + " " + " ".join(str(int(n)) for n in nums[:need])


def main():
    data = json.loads(OUT.read_text()) if OUT.exists() else {"draws": {}}
    cutoff = (dt.date.today() - dt.timedelta(days=KEEP_DAYS)).isoformat()
    for game, (ds, k, special) in GAMES.items():
        by_date = {r.split()[0]: r for r in data["draws"].get(game, [])}
        try:
            new = [x for x in (to_row(r, k, special) for r in fetch(ds)) if x]
        except Exception as e:  # keep old data if the feed is down
            print(f"{game}: fetch failed: {e}")
            continue
        for r in new:
            by_date[r.split()[0]] = r
        rows = sorted((r for d, r in by_date.items() if d >= cutoff), reverse=True)
        data["draws"][game] = rows
        print(f"{game}: {len(rows)} draws, latest {rows[0].split()[0] if rows else 'none'}")
    data["updated"] = dt.date.today().isoformat()
    OUT.write_text(json.dumps(data, indent=1) + "\n")


if __name__ == "__main__":
    main()
