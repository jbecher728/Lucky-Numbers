# Lucky Numbers

**Live app: https://jbecher728.github.io/Lucky-Numbers/** (the capital letters matter)

A one-page web app that generates lines for every New York Lottery draw game, weighted toward the numbers that came up most in recent winning results:

- **Jackpot games:** Powerball, Mega Millions, Millionaire for Life and NY Lotto.
- **Daily games:** Take 5, Pick 10, Numbers, Win 4, Quick Draw and Money Dots.

Money Dots is quick pick only, so the app shows its results and odds but doesn't pick numbers for it.

Zero guarantee, but hey, ya never know!

## Features

- **My Numbers tab:** tap balls on a grid to build your own lucky sets. Picked balls gray out and fly into a tray. Choose which games a set is for, then save it to your list. Saved sets appear on each game tab, are checked against the latest draw, and are included in the ticket checker. They are stored in your browser.
- **First-visit tutorial** (7 short steps), plus a **Menu** in the top right with How it works, About, Contact (GitHub Issues), Play responsibly, Privacy and your data (with a clear-my-data button), and My other apps (links to the Harbor hub).
- **Home tab** with current results for all three games: the latest numbers, the three draws before that, the jackpot and the next draw. Each game also has its own tab.
- **Latest results, jackpot and next draw:** each game shows its most recent winning numbers, the draw date, the current estimated jackpot (and cash value), and the day and date of the next drawing.
- **How these lines were chosen:** a step-by-step explanation of the method, using the real numbers behind your lines. Each line also has a tag showing its hot, mid and cold numbers, its total, and its odd count.
- **1, 2, 5, 10, 20 or 50 lines per game.** The set stays the same until the next drawing. Press **New set** to get another one.
- **Six methods:** Smart mix (most common recent numbers, kept to the totals and odd/even patterns most past draws had), most common numbers only, common pairs, a wheel of your top numbers, unpopular numbers, or random.
- **Look-back windows:** the last 30, 60 or 90 days, blended or on their own, or overdue numbers. Sliders let you set your own mix.
- **Filters:** skip the birthday range (1–31), mix odd and even numbers, and spread numbers across lines to cover more small prizes. No line repeats a past winning combination.
- **Heat grid:** shows how often each number and special ball came up in the last 30, 60 or 90 days.
- **Odds and cost calculator:** enter a number of lines to see the cost, the chance of any prize, and the odds for every prize level.
- **Ticket checker:** type in the winning numbers and your matches are circled.
- **Randomness check:** a chi-square test on the loaded draws.
- **Add newer results** by pasting them in. They're saved in your browser only.

## Data

Jackpots come from powerball.com, megamillions.com and LotteryUSA (for NY Lotto). If a source can't be read, the last value is kept. Draw results come from New York State Open Data ([data.ny.gov](https://data.ny.gov)), the official lottery results feed:

| Game | Dataset |
|---|---|
| Powerball | `d6yy-54nr` |
| Mega Millions | `5xaw-6ayf` |
| Millionaire for Life | `a4w9-a3tp` |
| NY Lotto | `6nbc-h7bj` |
| Take 5 | `dg63-4siq` |
| Pick 10 | `bycu-cw7c` |
| Numbers and Win 4 | `hsys-3def` |
| Quick Draw and Money Dots | `7sqk-ycpk` |

Quick Draw and Money Dots keep the latest 1,000 draws, and their look-back windows count draws (100, 300 or 1,000) instead of days.

- `data/draws.json` holds about a year of draws.
- `index.html` is built with that data inside it, so the app works anywhere, even offline.
- When the page is hosted where it can reach data.ny.gov (for example, GitHub Pages), it also loads the newest draws live.
- The **Update draw data** GitHub Action runs every morning. It fetches new draws and jackpots, rebuilds `index.html` and commits the changes. You can also run it by hand from the Actions tab.

## Run it

- **Locally:** open `index.html` in a browser.
- **GitHub Pages:** go to Settings → Pages, choose **Deploy from a branch**, then pick `main` and `/ (root)`.

## Develop

```bash
python scripts/update_data.py   # refresh data/draws.json from data.ny.gov
python scripts/build.py         # rebuild index.html from src/template.html
```

Edit `src/template.html`, not `index.html`, because the build overwrites `index.html`.

## The honest part

Lottery draws are independent, so past results can't predict the next draw. The app's own chi-square check shows that every game's history looks like pure chance. Every line has the same jackpot odds:

| Game | Jackpot odds |
|---|---|
| Powerball | 1 in 292,201,338 |
| Mega Millions | 1 in 290,472,336 |
| NY Lotto | 1 in 45,057,474 |

The filters only help you avoid numbers lots of other people play, so a win is less likely to be shared. Play for fun and within a budget.

If gambling stops being fun, help is free and confidential in New York: call 1-877-8-HOPENY or text HOPENY (467369).
