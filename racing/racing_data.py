# racing_data.py  version 1.4
"""Builds horses.csv (per-horse in-play stats from Betfair BSP files) and runners.csv (today's racecards).
Env: RACING_API_USER, RACING_API_PASS. Run daily by GitHub Actions. Python 3.10+, needs requests."""
import csv, io, os, sys, datetime as dt, statistics, collections
import time
import requests
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
DAYS = 120
MARKETS = ["ukwin", "irewin"]   # irewin file name is UNVERIFIED; failures are skipped
BASE = "https://promo.betfair.com/betfairsp/prices/dwbfprices{m}{d}.csv"

def norm(n):
    return "".join(c for c in n.upper().split("(")[0] if c.isalnum() or c == " ").strip()

def f(x):
    try: return float(x)
    except: return None

def horses():
    st = collections.defaultdict(lambda: dict(runs=0, wins=0, bsp=[], nw=[], last=""))
    today = dt.date.today()
    for i in range(1, DAYS + 1):
        d = (today - dt.timedelta(days=i)).strftime("%d%m%Y")
        for m in MARKETS:
            r = requests.get(BASE.format(m=m, d=d), headers=UA, timeout=30)
            print(m, d, r.status_code, len(r.text)) if i <= 3 else None
            if r.status_code != 200: continue
            for row in csv.DictReader(io.StringIO(r.text)):
                row = {k.strip().lower(): v for k, v in row.items()}
                bsp = f(row.get("bsp")); win = row.get("win_lose") == "1"
                if not bsp: continue
                s = st[norm(row["selection_name"])]
                s["runs"] += 1; s["wins"] += win; s["bsp"].append(bsp)
                s["last"] = max(s["last"], row["event_dt"][6:10] + row["event_dt"][3:5] + row["event_dt"][:2])
                lo, hi, vol = f(row.get("ipmin")), f(row.get("ipmax")), f(row.get("iptradedvol")) or 0
                if not win and lo and hi and 1.01 < lo < hi < 1001 and vol > 0:
                    s["nw"].append(lo / bsp)   # how far price shortened in-play (non-winners only)
    return st

def write_horses(st):
    with open("horses.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Horse", "Runs", "Wins", "AvgBSP", "NonWinInPlayRuns", "ShortenRuns", "MedianRatio", "LastRun"])
        for h, s in st.items():
            n = s["nw"]
            w.writerow([h, s["runs"], s["wins"], round(statistics.mean(s["bsp"]), 2), len(n),
                        sum(1 for x in n if x <= 0.6), round(statistics.median(n), 3) if n else "", s["last"]])

def runners():
    rows = []
    for day in ("today", "tomorrow"):
        rows += fetch_day(day)
    with open("runners.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Course", "Off", "Race", "Horse", "Jockey", "Trainer"])
        w.writerows(rows)

def to24(t):
    """API gives 12-hour times with no am/pm; UK/IRE racing starts ~11:00, so hours before 10 are afternoon."""
    try:
        h, m = str(t).split(":")[:2]
        h = int(h)
        if h < 10: h += 12
        return f"{h:02d}:{m[:2]}"
    except Exception:
        return t

def fetch_day(day):
    for attempt in range(4):
        time.sleep(2)   # free plan: 1 request per second
        r = requests.get("https://api.theracingapi.com/v1/racecards/free", params={"day": day},
                         auth=(os.environ["RACING_API_USER"], os.environ["RACING_API_PASS"]), timeout=30)
        if r.status_code != 429: break
    if r.status_code != 200:
        print(day, "API status", r.status_code); return []
    data = r.json()
    cards = data.get("racecards", data) if isinstance(data, dict) else data
    print("racecards:", len(cards), "keys:", list(cards[0].keys())[:12] if cards else None)
    print("regions:", sorted({str(c.get('region')) for c in cards}))
    out = []
    for c in cards:
        if c.get("region") is not None and str(c.get("region")).upper() not in ("GB", "IRE"): continue
        for ru in c.get("runners", []):
            out.append([c.get("course"), to24(c.get("off_time")), c.get("race_name"), ru.get("horse"), ru.get("jockey"), ru.get("trainer")])
    print(day, "UK/IRE runners:", len(out))
    return out

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "both"
    if mode in ("horses", "both"): write_horses(horses())
    if mode in ("runners", "both"): runners()
