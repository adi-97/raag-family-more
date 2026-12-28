import json
import os
import time
import urllib.parse
import urllib.request
from threading import Lock

FRESH_SECONDS = 30 * 60
TIMEOUT_SECONDS = 5
GEOCODE = "https://geocoding-api.open-meteo.com/v1/search?{query}"
FORECAST = "https://api.open-meteo.com/v1/forecast?{query}"
KINDS = (
    ((0,), "clear", "☀️"),
    ((1, 2), "partly", "⛅"),
    ((3,), "cloudy", "☁️"),
    ((45, 48), "fog", "🌫️"),
    (tuple(range(51, 68)) + (80, 81, 82), "rain", "🌧️"),
    (tuple(range(71, 78)) + (85, 86), "snow", "❄️"),
    ((95, 96, 99), "storm", "⛈️"),
)
RAIN_LIKELY = 60
HOT = 36

_places: dict[str, tuple[float, float, str] | None] = {}
_cache: dict[str, tuple[float, dict]] = {}
_lock = Lock()


def _get(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "Raag/1.0"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return json.loads(response.read(200_000))


def _place(city: str) -> tuple[float, float, str] | None:
    key = city.casefold()
    if key not in _places:
        found = _get(GEOCODE.format(query=urllib.parse.urlencode({"name": city, "count": 1, "countryCode": "IN"}))).get("results") or []
        _places[key] = (found[0]["latitude"], found[0]["longitude"], found[0]["name"]) if found else None
    return _places[key]


def kind_of(code: int) -> tuple[str, str]:
    return next(((kind, icon) for codes, kind, icon in KINDS if code in codes), ("cloudy", "☁️"))


def summarise(body: dict, place: str) -> dict:
    current, daily = body["current"], body["daily"]
    kind, icon = kind_of(int(current["weather_code"]))
    rain = daily.get("precipitation_probability_max", [None])[0]
    high = round(daily["temperature_2m_max"][0])
    return {
        "place": place,
        "kind": kind,
        "icon": icon,
        "now_c": round(current["temperature_2m"]),
        "high_c": high,
        "low_c": round(daily["temperature_2m_min"][0]),
        "rain_chance": rain,
        "umbrella": rain is not None and rain >= RAIN_LIKELY,
        "hot": high >= HOT,
    }


def _download(city: str) -> dict | None:
    place = _place(city)
    if place is None:
        return None
    lat, lon, name = place
    query = urllib.parse.urlencode({
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,weather_code",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "timezone": "Asia/Kolkata",
        "forecast_days": 1,
    })
    return summarise(_get(FORECAST.format(query=query)), name)


def weather(city: str) -> dict | None:
    if os.environ.get("WEATHER_FEED", "1") != "1" or not city.strip():
        return None
    key = city.casefold()
    with _lock:
        hit = _cache.get(key)
        if hit and time.monotonic() - hit[0] < FRESH_SECONDS:
            return hit[1]
    try:
        out = _download(city)
    except Exception:
        return hit[1] if hit else None
    if out is not None:
        with _lock:
            _cache[key] = (time.monotonic(), out)
    return out


def cached(city: str) -> dict | None:
    with _lock:
        hit = _cache.get(city.casefold()) if city else None
    return hit[1] if hit and time.monotonic() - hit[0] < FRESH_SECONDS else None


def spoken(city: str) -> str:
    w = cached(city)
    if not w or any(w.get(k) is None for k in ("place", "kind", "now_c", "high_c", "low_c")):
        return ""
    rain = f", {w['rain_chance']}% chance of rain" if w.get("rain_chance") is not None else ""
    return f"Today's weather in {w['place']}: {w['kind']}, {w['now_c']}°C now, high {w['high_c']}°C, low {w['low_c']}°C{rain}; tell her if she asks. "
