#!/usr/bin/env python3
"""Render the Kindle dashboard as a grayscale PNG.

Usage:
  python render.py                     # live weather, writes dash.png
  python render.py --mock              # fake weather (no network)
  python render.py --mock --today 2027-01-05   # pretend it is another day
  python render.py --size 1072x1448    # other screen size (Paperwhite 4)
"""
import argparse
import json
import math
import os
import sys
import urllib.request
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
INK, MID, SOFT, PAPER = 0, 90, 200, 255


# --------------------------------------------------------------- weather ----
def fetch_weather(lat, lon, tz):
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}"
        "&current=temperature_2m,weather_code,wind_speed_10m,wind_direction_10m,wind_gusts_10m"
        "&daily=weather_code,temperature_2m_max,temperature_2m_min,"
        "precipitation_probability_max,wind_speed_10m_max,wind_gusts_10m_max"
        "&temperature_unit=fahrenheit&wind_speed_unit=mph"
        f"&timezone={tz.replace('/', '%2F')}&forecast_days=7"
    )
    last = None
    for _ in range(3):
        try:
            with urllib.request.urlopen(url, timeout=25) as r:
                return json.load(r)
        except Exception as e:  # retry a couple of times
            last = e
    raise RuntimeError(f"weather fetch failed: {last}")


def mock_weather(seed, today):
    codes = [0, 2, 3, 61, 0, 1, 95]
    days = [(today + timedelta(d)).isoformat() for d in range(7)]
    return {
        "current": {"temperature_2m": 64.4 - seed * 12, "weather_code": codes[seed],
                    "wind_speed_10m": 5.1 + seed * 4, "wind_direction_10m": 300 - seed * 70,
                    "wind_gusts_10m": 11.0 + seed * 9},
        "daily": {
            "time": days,
            "weather_code": [codes[(seed + d) % 7] for d in range(7)],
            "temperature_2m_max": [71 - seed * 9 + d for d in range(7)],
            "temperature_2m_min": [49 - seed * 9 + d for d in range(7)],
            "precipitation_probability_max": [10, 0, 35, 70, 5, 0, 20],
            "wind_speed_10m_max": [9 + d for d in range(7)],
            "wind_gusts_10m_max": [22 + d * 3 + seed * 5 for d in range(7)],
        },
    }


def compass(deg):
    """Direction the wind is blowing FROM, as an 8-point compass label."""
    return ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][int((deg % 360) / 45.0 + 0.5) % 8]


def condition(code):
    if code in (0,):
        return "Clear", "sun"
    if code in (1,):
        return "Mostly clear", "sun"
    if code in (2,):
        return "Partly cloudy", "partly"
    if code in (3,):
        return "Overcast", "cloud"
    if code in (45, 48):
        return "Fog", "fog"
    if code in (51, 53, 55, 56, 57):
        return "Drizzle", "rain"
    if code in (61, 63, 65, 66, 67, 80, 81, 82):
        return "Rain", "rain"
    if code in (71, 73, 75, 77, 85, 86):
        return "Snow", "snow"
    if code in (95, 96, 99):
        return "Thunderstorms", "storm"
    return "--", "cloud"


# ----------------------------------------------------------------- icons ----
def draw_icon(img, kind, cx, cy, size):
    """Draw a weather icon centred on (cx, cy), `size` px square (4x supersampled)."""
    k = 4
    n = size * k
    tile = Image.new("L", (n, n), PAPER)
    d = ImageDraw.Draw(tile)
    u = n / 100.0

    def circle(x, y, r, fill):
        d.ellipse([(x - r) * u, (y - r) * u, (x + r) * u, (y + r) * u], fill=fill)

    def sun(x, y, r, rays=True):
        circle(x, y, r, INK)
        if rays:
            for i in range(8):
                a = math.radians(i * 45)
                d.line([(x + math.cos(a) * (r + 6) * 1) * u, (y + math.sin(a) * (r + 6)) * u,
                        (x + math.cos(a) * (r + 15)) * u, (y + math.sin(a) * (r + 15)) * u],
                       fill=INK, width=int(5 * u))

    def cloud(ox=0, oy=0, scale=1.0, fill=MID):
        def P(x, y):
            return (ox + x * scale, oy + y * scale)
        for (x, y, r) in [(34, 58, 17), (54, 46, 23), (74, 58, 17)]:
            px, py = P(x, y)
            circle(px, py, r * scale, fill)
        x0, y0 = P(22, 56)
        x1, y1 = P(86, 76)
        d.rounded_rectangle([x0 * u, y0 * u, x1 * u, y1 * u], radius=10 * u * scale, fill=fill)

    if kind == "sun":
        sun(50, 50, 20)
    elif kind == "partly":
        sun(34, 34, 14)
        cloud(8, 10, 0.95, MID)
    elif kind == "cloud":
        cloud(0, 0, 1.0, MID)
    elif kind == "fog":
        cloud(0, -12, 0.9, SOFT)
        for i, y in enumerate((70, 82, 94)):
            d.line([(14 + i * 4) * u, y * u, (86 - i * 4) * u, y * u], fill=INK, width=int(6 * u))
    elif kind == "rain":
        cloud(0, -10, 0.95, MID)
        for x in (32, 50, 68):
            d.line([x * u, 78 * u, (x - 7) * u, 94 * u], fill=INK, width=int(6 * u))
    elif kind == "snow":
        cloud(0, -10, 0.95, MID)
        for x, y in ((32, 86), (50, 92), (68, 86)):
            circle(x, y, 5, INK)
    elif kind == "storm":
        cloud(0, -12, 0.95, MID)
        d.polygon([(52 * u, 66 * u), (36 * u, 90 * u), (49 * u, 90 * u), (43 * u, 108 * u),
                   (68 * u, 82 * u), (54 * u, 82 * u), (62 * u, 66 * u)], fill=INK)
    tile = tile.resize((size, size), Image.LANCZOS)
    img.paste(tile, (int(cx - size / 2), int(cy - size / 2)))


# ------------------------------------------------------------------ misc ----
def load_events(path, today):
    events = []
    with open(path) as f:
        for raw in f:
            raw = raw.strip()
            if not raw or raw.startswith("#"):
                continue
            parts = [p.strip() for p in raw.split("|")]
            try:
                start = date.fromisoformat(parts[0])
            except ValueError:
                print(f"skipping bad line: {raw}", file=sys.stderr)
                continue
            label = parts[1] if len(parts) > 1 else "Event"
            end = start
            forecast = False
            for extra in parts[2:]:
                if extra.lower() == "forecast":
                    forecast = True
                elif extra:
                    try:
                        end = date.fromisoformat(extra)
                    except ValueError:
                        pass
            if end < today:
                continue  # already over
            events.append({"start": start, "end": end, "label": label, "forecast": forecast})
    events.sort(key=lambda e: e["start"])
    return events


def span_text(a, b):
    if a == b:
        return a.strftime("%b ") + str(a.day)
    if a.month == b.month:
        return f"{a.strftime('%b')} {a.day}\u2013{b.day}"
    return f"{a.strftime('%b')} {a.day} \u2013 {b.strftime('%b')} {b.day}"


def days_text(ev, today):
    if ev["start"] <= today <= ev["end"]:
        return "NOW" if ev["end"] > ev["start"] else "TODAY"
    n = (ev["start"] - today).days
    return "1 day" if n == 1 else f"{n} days"


# ---------------------------------------------------------------- render ----
def render(cfg, today, now, wx, events, size):
    W, H = size
    S = W / 600.0

    def u(v):
        return int(round(v * S))

    def font(w, px):
        return ImageFont.truetype(os.path.join(HERE, "fonts", f"Inter-{w}.otf"), u(px))

    img = Image.new("L", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    M = u(28)  # side margin

    # ---- header
    d.text((M, u(26)), today.strftime("%A").upper(), font=font("ExtraBold", 30), fill=INK)
    d.text((M, u(62)), today.strftime("%B ") + str(today.day) + today.strftime(", %Y"),
           font=font("Medium", 20), fill=MID)
    upd = now.strftime("%I:%M %p").lstrip("0")
    d.text((W - M, u(40)), "Updated " + upd, font=font("Regular", 15), fill=MID, anchor="rm")
    y = u(100)
    d.line([M, y, W - M, y], fill=INK, width=max(2, u(2)))

    # ---- two weather columns
    colw = (W - 2 * M) // 2
    for i, key in enumerate(("home", "track")):
        place = cfg["places"][key]
        x0 = M + i * colw
        pad = u(8) if i == 0 else u(18)
        x = x0 + (0 if i == 0 else pad)
        d.text((x, u(118)), place["name"].upper(), font=font("Bold", 15), fill=MID)
        w = wx.get(key)
        if w is None:
            d.text((x, u(160)), "No data", font=font("Medium", 24), fill=MID)
            continue
        cur, day = w["current"], w["daily"]
        label, kind = condition(cur["weather_code"])
        draw_icon(img, kind, x + u(36), u(190), u(72))
        d.text((x + u(84), u(168)), f"{round(cur['temperature_2m'])}\u00b0",
               font=font("ExtraBold", 58), fill=INK)
        d.text((x, u(236)), label, font=font("Bold", 20), fill=INK)
        d.text((x, u(266)),
               f"H {round(day['temperature_2m_max'][0])}\u00b0  \u00b7  L {round(day['temperature_2m_min'][0])}\u00b0",
               font=font("Medium", 18), fill=INK)
        d.text((x, u(292)), f"Rain {day['precipitation_probability_max'][0]}%",
               font=font("Regular", 15), fill=MID)
        # wind gets its own, bolder lines
        d.text((x, u(318)),
               f"Wind {round(cur['wind_speed_10m'])} mph {compass(cur['wind_direction_10m'])}",
               font=font("ExtraBold", 22), fill=INK)
        d.text((x, u(348)),
               f"Gusts {round(cur['wind_gusts_10m'])}  \u00b7  peak today {round(day['wind_gusts_10m_max'][0])} mph",
               font=font("Medium", 16), fill=MID)
    d.line([M + colw, u(116), M + colw, u(376)], fill=SOFT, width=max(1, u(2)))
    y = u(392)
    d.line([M, y, W - M, y], fill=INK, width=max(2, u(2)))

    # ---- race weekend forecast / next-event hero
    hero = next((e for e in events if e["forecast"]), None)
    y = u(408)
    track = wx.get("track")
    show_fc = (hero and track and (hero["start"] - today).days <= 6 and today <= hero["end"])
    if show_fc:
        d.text((M, y), f"{hero['label'].upper()}  \u00b7  FORECAST", font=font("Bold", 15), fill=MID)
        d.text((W - M, y), f"{days_text(hero, today)}", font=font("ExtraBold", 17), fill=INK, anchor="ra")
        days = []
        dd = hero["start"]
        while dd <= hero["end"] and len(days) < 4:
            days.append(dd)
            dd += timedelta(1)
        times = track["daily"]["time"]
        n = len(days)
        cw = (W - 2 * M) // n
        for j, dd in enumerate(days):
            cx = M + j * cw + cw // 2
            d.text((cx, y + u(30)), dd.strftime("%a").upper(), font=font("Bold", 17), fill=INK, anchor="ma")
            iso = dd.isoformat()
            if iso in times:
                k = times.index(iso)
                dly = track["daily"]
                _, kind = condition(dly["weather_code"][k])
                draw_icon(img, kind, cx, y + u(80), u(52))
                d.text((cx, y + u(114)),
                       f"{round(dly['temperature_2m_max'][k])}\u00b0 / {round(dly['temperature_2m_min'][k])}\u00b0",
                       font=font("Bold", 18), fill=INK, anchor="ma")
                d.text((cx, y + u(138)),
                       f"Rain {dly['precipitation_probability_max'][k]}%",
                       font=font("Regular", 14), fill=MID, anchor="ma")
                d.text((cx, y + u(158)),
                       f"Wind {round(dly['wind_speed_10m_max'][k])} \u00b7 gusts {round(dly['wind_gusts_10m_max'][k])}",
                       font=font("Medium", 14), fill=INK, anchor="ma")
            else:
                d.text((cx, y + u(100)), "Done" if dd < today else "--",
                       font=font("Bold", 22), fill=MID, anchor="ma")
            if j:
                d.line([M + j * cw, y + u(30), M + j * cw, y + u(182)], fill=SOFT, width=max(1, u(2)))
        y += u(198)
    elif hero:
        d.text((M, y), "NEXT RACE", font=font("Bold", 15), fill=MID)
        d.text((M, y + u(24)), str((hero["start"] - today).days), font=font("ExtraBold", 84), fill=INK)
        nb = d.textlength(str((hero["start"] - today).days), font=font("ExtraBold", 84))
        d.text((M + nb + u(14), y + u(78)), "days", font=font("Bold", 26), fill=INK)
        d.text((W - M, y + u(40)), hero["label"], font=font("ExtraBold", 28), fill=INK, anchor="ra")
        d.text((W - M, y + u(80)), span_text(hero["start"], hero["end"]) + "  \u00b7  Chuckwalla",
               font=font("Medium", 17), fill=MID, anchor="ra")
        y += u(150)
    d.line([M, y, W - M, y], fill=INK, width=max(2, u(2)))

    # ---- countdown list
    y += u(14)
    d.text((M, y), "COUNTDOWNS", font=font("Bold", 15), fill=MID)
    y += u(30)
    rows = [e for e in events if e is not hero]
    avail = H - y - u(16)
    rh = max(u(34), min(u(62), avail // max(1, len(rows)))) if rows else u(60)
    maxrows = max(1, avail // rh)
    compact = rh < u(52)   # tight on space: label and date share one line
    for e in rows[:maxrows]:
        if compact:
            d.text((M, y + rh // 2), e["label"], font=font("Bold", 21), fill=INK, anchor="lm")
            lw = d.textlength(e["label"], font=font("Bold", 21))
            d.text((M + lw + u(14), y + rh // 2 + u(2)), span_text(e["start"], e["end"]),
                   font=font("Regular", 14), fill=MID, anchor="lm")
            d.text((W - M, y + rh // 2), days_text(e, today), font=font("ExtraBold", 26), fill=INK, anchor="rm")
        else:
            d.text((M, y + rh // 2 - u(9)), e["label"], font=font("Bold", 21), fill=INK, anchor="lm")
            d.text((M, y + rh // 2 + u(14)), span_text(e["start"], e["end"]), font=font("Regular", 14),
                   fill=MID, anchor="lm")
            d.text((W - M, y + rh // 2), days_text(e, today), font=font("ExtraBold", 30), fill=INK, anchor="rm")
        d.line([M, y + rh - 1, W - M, y + rh - 1], fill=SOFT, width=max(1, u(1)))
        y += rh
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--today", help="YYYY-MM-DD override (testing)")
    ap.add_argument("--size", help="WxH override, e.g. 1072x1448")
    ap.add_argument("--out", default=os.path.join(HERE, "dash.png"))
    a = ap.parse_args()

    cfg = json.load(open(os.path.join(HERE, "config.json")))
    tz = ZoneInfo(cfg["timezone"])
    now = datetime.now(tz)
    today = date.fromisoformat(a.today) if a.today else now.date()
    size = tuple(int(v) for v in a.size.lower().split("x")) if a.size else (cfg["width"], cfg["height"])

    wx = {}
    for i, (key, p) in enumerate(cfg["places"].items()):
        try:
            wx[key] = mock_weather(i * 2, today) if a.mock else fetch_weather(p["lat"], p["lon"], cfg["timezone"])
        except Exception as e:
            print(e, file=sys.stderr)
            wx[key] = None
    if not a.mock and all(v is None for v in wx.values()):
        sys.exit("no weather at all: not overwriting the last good image")

    events = load_events(os.path.join(HERE, "dates.txt"), today)
    img = render(cfg, today, now, wx, events, size)
    img.save(a.out, "PNG", optimize=True)
    print("wrote", a.out, img.size)


if __name__ == "__main__":
    main()
