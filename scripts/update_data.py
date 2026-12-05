"""Pull the latest official draws from New York State Open Data (data.ny.gov)
and merge them into data/draws.json. Run weekly by GitHub Actions."""
import datetime as dt
import json
import pathlib
import re
import urllib.request
from zoneinfo import ZoneInfo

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


# ---- jackpots (best effort: keep the previous value if a source can't be read) ----
UA = {"User-Agent": "Mozilla/5.0 (lucky-numbers updater)"}
SCHED = {"pb": ([0, 2, 5], (22, 59)), "mm": ([1, 4], (23, 0)), "lotto": ([2, 5], (20, 15))}  # Mon=0
MIN_JP = {"pb": 20e6, "mm": 20e6, "lotto": 1e6}


def next_draw(game):
    days, (h, m) = SCHED[game]
    now = dt.datetime.now(ZoneInfo("America/New_York"))
    for i in range(9):
        d = (now + dt.timedelta(days=i)).date()
        if d.weekday() in days and (i > 0 or (now.hour, now.minute) < (h, m)):
            return d.isoformat()


def get(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def money(num, unit):
    v = float(num.replace(",", ""))
    return v * {"million": 1e6, "billion": 1e9}.get(unit.lower(), 1)


AMT = r"\$\s*([\d.,]+)\s*(Million|Billion)"


def jp_powerball():
    try:
        html = get("https://www.powerball.com/")
        a = re.search(r"Estimated Jackpot.{0,600}?" + AMT, html, re.S | re.I)
        c = re.search(r"Cash Value.{0,300}?" + AMT, html, re.S | re.I)
        return money(*a.groups()), (money(*c.groups()) if c else None)
    except Exception as e:  # powerball.com may render the amount with script; fall back
        print(f"pb: powerball.com unreadable ({e}), trying LotteryUSA")
        html = get("https://www.lotteryusa.com/powerball/")
        a = re.search(r"(?:Est\.?|Estimated|Next)\s*jackpot.{0,200}?" + AMT, html, re.S | re.I)
        c = re.search(r"Cash.{0,80}?" + AMT, html, re.S | re.I)
        return money(*a.groups()), (money(*c.groups()) if c else None)


def jp_megamillions():
    raw = get("https://www.megamillions.com/cmspages/utilservice.asmx/GetLatestDrawData",
              data=b"{}", headers={"Content-Type": "application/json; charset=utf-8"})
    inner = json.loads(json.loads(raw)["d"])
    j = inner["Jackpot"]
    return float(j["NextPrizePool"]), float(j.get("NextCashValue") or 0) or None


def jp_lotto():
    html = get("https://www.lotteryusa.com/new-york/lotto/")
    a = re.search(r"(?:Est\.?|Estimated|Next)\s*jackpot.{0,200}?" + AMT, html, re.S | re.I)
    return money(*a.groups()), None


def update_jackpots(data):
    jps = data.setdefault("jackpots", {})
    for game, fn, src in (("pb", jp_powerball, "powerball.com"),
                          ("mm", jp_megamillions, "megamillions.com"),
                          ("lotto", jp_lotto, "lotteryusa.com")):
        try:
            amount, cash = fn()
            if amount < MIN_JP[game]:
                raise ValueError(f"implausible amount {amount}")
            jps[game] = {"amount": amount, "cash": cash, "for": next_draw(game),
                         "asof": dt.date.today().isoformat(), "src": src}
            print(f"{game} jackpot: {amount:,.0f} (cash {cash})")
        except Exception as e:
            print(f"{game} jackpot: kept previous value ({e})")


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
    update_jackpots(data)
    data["updated"] = dt.date.today().isoformat()
    OUT.write_text(json.dumps(data, indent=1) + "\n")


if __name__ == "__main__":
    main()
