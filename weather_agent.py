"""A no-key Python weather assistant powered by Open-Meteo."""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

WMO_CONDITIONS = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Depositing rime fog",
    51: "Light drizzle", 53: "Moderate drizzle", 55: "Dense drizzle",
    56: "Light freezing drizzle", 57: "Dense freezing drizzle",
    61: "Light rain", 63: "Moderate rain", 65: "Heavy rain",
    66: "Light freezing rain", 67: "Heavy freezing rain",
    71: "Light snow", 73: "Moderate snow", 75: "Heavy snow", 77: "Snow grains",
    80: "Light rain showers", 81: "Moderate rain showers", 82: "Heavy rain showers",
    85: "Light snow showers", 86: "Heavy snow showers",
    95: "Thunderstorm", 96: "Thunderstorm with light hail", 99: "Thunderstorm with heavy hail"
}


class WeatherError(Exception):
    """A user-readable error with no credentials or stack trace."""


@dataclass(frozen=True)
class Place:
    name: str
    region: str
    country: str
    latitude: float
    longitude: float

    @property
    def label(self) -> str:
        return ", ".join(dict.fromkeys(part for part in (self.name, self.region, self.country) if part))


def fetch_json(url: str, params: dict[str, Any], timeout: float = 10.0) -> dict[str, Any]:
    request = Request(f"{url}?{urlencode(params)}", headers={
        "Accept": "application/json",
        "User-Agent": "WeatherAgent-educational-demo/1.0",
    })
    try:
        with urlopen(request, timeout=timeout) as response:
            data = json.load(response)
    except HTTPError as exc:
        if exc.code == 429:
            raise WeatherError("The weather API is rate-limited. Please try later.") from exc
        raise WeatherError(f"Open-Meteo returned HTTP {exc.code}. Try again later.") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise WeatherError("Could not reach Open-Meteo. Check your internet connection or try --demo.") from exc
    except (ValueError, UnicodeError) as exc:
        raise WeatherError("Open-Meteo returned invalid JSON.") from exc
    if not isinstance(data, dict):
        raise WeatherError("Open-Meteo returned unexpected data.")
    if data.get("error"):
        raise WeatherError(f"Open-Meteo reported an error: {data.get('reason', 'Unknown error')}")
    return data


Fetcher = Callable[[str, dict[str, Any]], dict[str, Any]]


def search_places(city: str, country: str | None = None, fetch: Fetcher = fetch_json) -> list[Place]:
    city = city.strip()
    if len(city) < 2:
        raise WeatherError("Enter a city name with at least two characters.")
    params: dict[str, Any] = {"name": city, "count": 10, "language": "en", "format": "json"}
    if country is not None:
        country = country.strip().upper()
        if len(country) != 2 or not country.isascii() or not country.isalpha():
            raise WeatherError("Country must be a two-letter ISO country code (e.g. PK).")
        params["countryCode"] = country
    data = fetch(GEOCODING_URL, params)
    results = data.get("results") or []
    if not isinstance(results, list):
        raise WeatherError("The geocoding service returned unexpected data.")
    places = []
    seen = set()
    for entry in results:
        try:
            name = str(entry["name"])
            lat, lon = float(entry["latitude"]), float(entry["longitude"])
            if not math.isfinite(lat) or not math.isfinite(lon) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
                continue
            place = Place(name, entry.get("admin1") or "", entry.get("country") or "", lat, lon)
        except (KeyError, TypeError, ValueError):
            continue
        key = (place.label, place.latitude, place.longitude)
        if key not in seen:
            places.append(place)
            seen.add(key)
    if not places:
        raise WeatherError(f"No matching locations for {city!r}. Try another spelling or use --country.")
    return places


def choose_place(places: list[Place], choice: int | None = None) -> Place:
    if choice is None and len(places) == 1:
        return places[0]
    if choice is None:
        print("Multiple locations found:")
        for i, place in enumerate(places, start=1):
            print(f"  {i}. {place.label} ({place.latitude:.2f}, {place.longitude:.2f})")
        if not sys.stdin.isatty():
            raise WeatherError("Choose the correct location by re-running with --choice NUMBER.")
        try:
            choice = int(input("Location number: ").strip())
        except (ValueError, EOFError) as exc:
            raise WeatherError("Enter a valid location number.") from exc
    if not 1 <= choice <= len(places):
        raise WeatherError(f"Location number must be between 1 and {len(places)}.")
    return places[choice - 1]


def get_forecast(place: Place, days: int = 3, fetch: Fetcher = fetch_json) -> dict[str, Any]:
    if not 1 <= days <= 7:
        raise WeatherError("Forecast length must be from 1 to 7 days.")
    return fetch(FORECAST_URL, {
        "latitude": place.latitude,
        "longitude": place.longitude,
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "timezone": "auto",
        "forecast_days": days,
        "temperature_unit": "celsius",
        "wind_speed_unit": "kmh",
    })


def number(value: Any, unit: str) -> str:
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return f"{value:g}{unit}"
    return "unavailable"


def condition(code: Any) -> str:
    if not isinstance(code, (int, float)) or isinstance(code, bool) or not math.isfinite(code):
        return "Unavailable"
    return WMO_CONDITIONS.get(code, f"Unknown condition (WMO {code})")


def render_weather(place: Place, forecast: dict[str, Any], demo: bool = False) -> str:
    current = forecast.get("current")
    daily = forecast.get("daily")
    if not isinstance(current, dict) or not isinstance(daily, dict) or not current or not daily:
        raise WeatherError("The forecast response is missing weather information.")
    dates = daily.get("time")
    if not isinstance(dates, list) or not dates:
        raise WeatherError("The forecast response is missing forecast dates.")

    def daily_value(key: str, index: int) -> Any:
        values = daily.get(key)
        return values[index] if isinstance(values, list) and index < len(values) else None

    lines = [
        "OFFLINE DEMO — fictional values, not a live forecast" if demo else "LIVE API — forecast/model estimates",
        f"Weather for {place.label}",
        f"Coordinates: {place.latitude:.2f}, {place.longitude:.2f}",
        f"Local time: {current.get('time') or 'unavailable'} ({forecast.get('timezone') or 'timezone unavailable'})",
        f"Condition: {condition(current.get('weather_code'))}",
        f"Temperature: {number(current.get('temperature_2m'), ' °C')}",
        f"Feels like: {number(current.get('apparent_temperature'), ' °C')}",
        f"Humidity: {number(current.get('relative_humidity_2m'), '%')}",
        f"Wind: {number(current.get('wind_speed_10m'), ' km/h')}",
        "",
        "Daily forecast  |  Low / High  |  Maximum rain probability",
    ]
    for i, day in enumerate(dates):
        low = number(daily_value("temperature_2m_min", i), " °C")
        high = number(daily_value("temperature_2m_max", i), " °C")
        rain = number(daily_value("precipitation_probability_max", i), "%")
        description = condition(daily_value("weather_code", i))
        lines.append(f"{day}: {description} | {low} / {high} | {rain}")
    lines += [
        "",
        "Data source: Open-Meteo (https://open-meteo.com/); location data: GeoNames."
        if not demo else "Demo values are synthetic; no network requests were made.",
        "Educational project — not intended for safety-critical weather decisions.",
    ]
    return "\n".join(lines)


def demo_weather(days: int = 3) -> tuple[Place, dict[str, Any]]:
    """A reproducible synthetic fixture, not actual observed weather."""
    days = min(days, 7)
    place = Place("Demo City", "Example Region", "Example Country", 30.0, 70.0)
    return place, {
        "timezone": "UTC", "current": {
            "time": "2025-01-01T12:00", "temperature_2m": 24.0,
            "apparent_temperature": 25.0, "relative_humidity_2m": 50,
            "weather_code": 2, "wind_speed_10m": 12.0,
        }, "daily": {
            "time": [f"2025-01-0{i}" for i in range(1, days + 1)],
            "weather_code": [2, 61, 0, 3, 1, 80, 0][:days],
            "temperature_2m_min": [17, 18, 16, 13, 14, 12, 11][:days],
            "temperature_2m_max": [26, 24, 25, 24, 22, 20, 25][:days],
            "precipitation_probability_max": [15, 80, 5, 30, 10, 70, 0][:days],
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Free educational weather assistant using Open-Meteo.")
    parser.add_argument("city", nargs="?", help="City name in quotes when it contains spaces")
    parser.add_argument("--country", help="Optional country code (e.g. PK, US, GB)")
    parser.add_argument("--choice", type=int, help="Select numbered result if more than one city matches")
    parser.add_argument("--days", type=int, choices=range(1, 8), default=3, metavar="1-7", help="Number of forecast days (default: 3)")
    parser.add_argument("--demo", action="store_true", help="Show an explicitly fictional offline example")
    args = parser.parse_args(argv)
    try:
        if args.demo:
            place, forecast = demo_weather(args.days)
        else:
            city = args.city
            if city is None:
                if not sys.stdin.isatty():
                    raise WeatherError("Pass a city (e.g. Lahore) or use --demo.")
                city = input("Enter city: ")
            place = choose_place(search_places(city, args.country), args.choice)
            forecast = get_forecast(place, args.days)
        print(render_weather(place, forecast, demo=args.demo))
        return 0
    except (WeatherError, EOFError, KeyboardInterrupt) as exc:
        print(f"Error: {exc or 'Cancelled.'}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
