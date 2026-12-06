"""Pull the latest official draws from New York State Open Data (data.ny.gov)
and merge them into data/draws.json. Run daily by GitHub Actions."""
import datetime as dt
import json
import pathlib
import re
import urllib.request
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "draws.json"

# Row format in data/draws.json: "YYYY-MM-DD[@tag] n n n ..." newest first.
#   tag: "m" midday / "e" evening for twice-daily games, "HH:MM" for Quick Draw.
KEEP_DAYS = 400
KEEP_FAST = 1000   # Quick Draw / Money Dots: keep the latest 1000 draws (about 3 days)


def nums(v):
    return [int(x) for x in re.findall(r"\d+", str(v or ""))]


def day(rec):
    d = str(rec.get("draw_date", ""))[:10]
    return d if re.match(r"\d{4}-\d{2}-\d{2}$", d) else None


def lotto_rows(k, special_field=None, inline_special=False):
    """5/6-number games. Special ball either inside winning_numbers or its own field."""
    def parse(rec):
        d, v = day(rec), nums(rec.get("winning_numbers"))
        if special_field:
            v = v[:k] + nums(rec.get(special_field))[:1]
        need = k + (1 if (special_field or inline_special) else 0)
        return [f"{d} " + " ".join(map(str, v[:need]))] if d and len(v) >= need else []
    return parse


def twice(field_m, field_e, k=None, digits=None):
    """Twice-daily games: one record per day with midday and evening fields."""
    def parse(rec):
        d, out = day(rec), []
        for tag, f in (("m", field_m), ("e", field_e)):
            raw = rec.get(f)
            if not d or raw in (None, ""):
                continue
            if digits:   # Numbers / Win 4 come as strings and drop leading zeros ("88" = 0-8-8)
                s = re.sub(r"\D", "", str(raw)).zfill(digits)
                v = [int(c) for c in s[-digits:]]
            else:
                v = nums(raw)[:k]
                if len(v) < k:
                    continue
            out.append(f"{d}@{tag} " + " ".join(map(str, v)))
        return out
    return parse


def pick10(rec):
    d, v = day(rec), nums(rec.get("winning_numbers"))
    return [f"{d} " + " ".join(map(str, v[:20]))] if d and len(v) >= 20 else []


def qd_time(rec):
    t = re.match(r"(\d{1,2}):(\d{2})", str(rec.get("draw_time", "")))
    return f"{int(t.group(1)):02d}:{t.group(2)}" if t else None


def quickdraw(rec):
    d, t, v = day(rec), qd_time(rec), nums(rec.get("winning_numbers"))
    return [f"{d}@{t} " + " ".join(map(str, v[:20]))] if d and t and len(v) >= 20 else []


def moneydots(rec):
    d, t = day(rec), qd_time(rec)
    dot, prize = nums(rec.get("money_dots_winning_number")), nums(rec.get("money_dots_prize_amount"))
    return [f"{d}@{t} {dot[0]} {prize[0] if prize else 0}"] if d and t and dot else []


DATE_Q = "?$order=draw_date%20DESC&$limit={n}"
QD_Q = "?$order=draw_number%20DESC&$limit=1000"
# game: (dataset, query, parser, fast)
GAMES = {
    "pb": ("d6yy-54nr", DATE_Q.format(n=250), lotto_rows(5, inline_special=True), False),
    "mm": ("5xaw-6ayf", DATE_Q.format(n=250), lotto_rows(5, special_field="mega_ball"), False),
    "lotto": ("6nbc-h7bj", DATE_Q.format(n=250), lotto_rows(6), False),
    "mfl": ("a4w9-a3tp", DATE_Q.format(n=420), lotto_rows(5, special_field="mill_ball"), False),
    "take5": ("dg63-4siq", DATE_Q.format(n=420), twice("midday_winning_numbers", "evening_winning_numbers", k=5), False),
    "pick10": ("bycu-cw7c", DATE_Q.format(n=420), pick10, False),
    "numbers": ("hsys-3def", DATE_Q.format(n=420), twice("midday_daily", "evening_daily", digits=3), False),
    "win4": ("hsys-3def", DATE_Q.format(n=420), twice("midday_win_4", "evening_win_4", digits=4), False),
    "qd": ("7sqk-ycpk", QD_Q, quickdraw, True),
    "dots": ("7sqk-ycpk", QD_Q, moneydots, True),
}


def fetch(dataset, query, cache={}):
    url = f"https://data.ny.gov/resource/{dataset}.json{query}"
    if url not in cache:
        req = urllib.request.Request(url, headers={"User-Agent": "lucky-numbers-updater"})
        with urllib.request.urlopen(req, timeout=90) as r:
            cache[url] = json.load(r)
    return cache[url]


def key(row):
    """Sort key: date, then midday < evening, or Quick Draw clock time."""
    head = row.split()[0]
    d, _, tag = head.partition("@")
    if tag in ("m", "e"):
        return (d, 1 if tag == "m" else 2)
    if ":" in tag:
        h, m = tag.split(":")
        return (d, int(h) * 60 + int(m))
    return (d, 0)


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
    for game, (ds, query, parse, fast) in GAMES.items():
        by_key = {r.split()[0]: r for r in data["draws"].get(game, [])}
        try:
            for rec in fetch(ds, query):
                for r in parse(rec):
                    by_key[r.split()[0]] = r
        except Exception as e:  # keep old data if the feed is down
            print(f"{game}: fetch failed: {e}")
            continue
        rows = sorted(by_key.values(), key=key, reverse=True)
        rows = rows[:KEEP_FAST] if fast else [r for r in rows if r[:10] >= cutoff]
        data["draws"][game] = rows
        print(f"{game}: {len(rows)} draws, latest {rows[0].split()[0] if rows else 'none'}")
    update_jackpots(data)
    data["updated"] = dt.date.today().isoformat()
    OUT.write_text(json.dumps(data, indent=1) + "\n")


if __name__ == "__main__":
    main()
