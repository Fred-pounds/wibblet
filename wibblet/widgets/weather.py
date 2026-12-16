"""Live weather from Open-Meteo (no key needed)."""
import wibblet.widgets  # noqa: F401  (GTK setup)
import json
import os
import time

from wibblet import core


# ---------------------------------------------------------------- live weather (Open-Meteo, no key)
WEATHER_FILE = os.path.join(core.HOME, "weather.json")


def weather_kind(code):
    if code in (95, 96, 99):
        return "storm"
    if 51 <= code <= 67 or 80 <= code <= 82:
        return "rain"
    if code in (2, 3, 45, 48) or 71 <= code <= 77:
        return "cloudy"
    return "clear"


WEATHER_EMOJI = {"clear": "☀️", "cloudy": "⛅", "rain": "🌧️", "storm": "⛈️"}


def read_weather(max_age=3 * 3600):
    try:
        with open(WEATHER_FILE) as f:
            w = json.load(f)
        return w if time.time() - w.get("t", 0) < max_age else None
    except (OSError, ValueError):
        return None


def fetch_weather():
    import urllib.request
    place = core.settings().get("place")  # set with: fun place "Your City"
    if not place:
        return None
    url = ("https://api.open-meteo.com/v1/forecast?latitude=%.4f&longitude=%.4f"
           "&current=temperature_2m,weather_code,is_day&timezone=auto" % (place["lat"], place["lon"]))
    try:
        with urllib.request.urlopen(url, timeout=15) as r:
            cur = json.load(r)["current"]
    except Exception as e:  # offline is fine: keep the last reading
        print("weather:", e, flush=True)
        return None
    code = int(cur.get("weather_code", 0))
    w = {"t": time.time(), "code": code, "kind": weather_kind(code), "temp": round(cur.get("temperature_2m", 0)),
         "is_day": bool(cur.get("is_day", 1)), "place": place["name"]}
    if core.settings().get("weather_test"):  # `fun weather rain` etc. for trying it out
        w["kind"] = core.settings()["weather_test"]
    with open(WEATHER_FILE, "w") as f:
        json.dump(w, f)
    return w
