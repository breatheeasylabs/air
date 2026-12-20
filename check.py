#!/usr/bin/env python3
"""Checks everything the stall TV depends on. Prints OK or one PROBLEM line per fault (exit 1). Run: python3 -I ~/stall-aqi/check.py"""
import json, re, time, urllib.request as u
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
PAGE = "https://breatheeasylabs.github.io/air/"
DATA = "https://stall-aqi-readings-development.zohostratus.in/readings.json"
LIVE = "https://stall-aqi-60085775563.development.catalystserverless.in/server/aqi/?live=1"
def get(url):
    err = None
    for i in range(3):                      # one network blip is not a fault
        try:
            q = ("&" if "?" in url else "?") + "x=" + str(time.time_ns())
            return u.urlopen(u.Request(url + q, headers={"User-Agent": "Mozilla/5.0"}), timeout=20).read().decode(), None
        except Exception as e: err = f"{type(e).__name__}: {e}"; time.sleep(2)
    return None, err
now = datetime.now(timezone.utc); IST = timezone(timedelta(hours=5, minutes=30)); bad = []; info = []
def age(s, fmt, tz): return (now - datetime.strptime(s, fmt).replace(tzinfo=tz)).total_seconds() / 60
with ThreadPoolExecutor(3) as p: (page, e1), (data, e2), (live, e3) = p.map(get, (PAGE, DATA, LIVE))
if e1: bad.append("page not loading: " + e1)
elif "showFrame" not in page or "stationName" not in page: bad.append("page is not the expected version")
if e2: bad.append("readings file not loading: " + e2)
else:
    d = json.loads(data)
    a = age(d["savedAt"][:19], "%Y-%m-%dT%H:%M:%S", timezone.utc)
    if a > 5: bad.append(f"cloud job stopped saving, last save {a:.0f} min ago")
    o = d.get("outdoor") or {}
    if o.get("aqi") is None: bad.append("no outdoor reading")
    else:
        a = age(o["updated"], "%d-%m-%Y %H:%M:%S", IST)
        info.append(f"outdoor {o['aqi']} from {o['station']}, {a:.0f} min old")
        if a > 130: bad.append(f"outdoor reading is {a:.0f} min old (TV greys out at 180)")
    if d.get("errors"): (bad if "airveda" in d["errors"] else info).append("source errors: " + json.dumps(d["errors"]))
    c = d.get("cabin") or {}
    if live:
        try:
            l = json.loads(live).get("cabin") or {}
            if l.get("updated") and l["updated"] >= (c.get("updated") or ""): c = l
        except ValueError: pass
    if c.get("aqi") is None: bad.append("no cabin reading")
    else:
        a = age(c["updated"], "%Y-%m-%d %H:%M:%S", timezone.utc)
        info.append(f"cabin {c['aqi']}, {a:.0f} min old")
        if a > 15: bad.append(f"CABIN MONITOR not reporting for {a:.0f} min (TV dims at 30; needs power/Wi-Fi at the stall)")
if e3: bad.append("10-second live path down (TV falls back to the 1-minute file): " + e3)
print(datetime.now(IST).strftime("%-I:%M %p"), "PROBLEM" if bad else "OK", "|", "; ".join(info))
for b in bad: print("PROBLEM:", b)
raise SystemExit(bool(bad))
