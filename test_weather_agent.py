import contextlib
import io
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError

from weather_agent import (
    FORECAST_URL, GEOCODING_URL, WeatherError, Place, choose_place, condition,
    demo_weather, fetch_json, get_forecast, render_weather, search_places,
)


class WeatherAgentTests(unittest.TestCase):
    def test_location_search_respects_country_filters(self):
        calls = []

        def fake_fetch(url, params):
            calls.append((url, params))
            return {"results": [
                {"name": "Lahore", "admin1": "Punjab", "country": "Pakistan",
                 "latitude": 31.55, "longitude": 74.34},
                {"name": "Lahore", "latitude": "invalid", "longitude": 74.34},
            ]}

        places = search_places(" Lahore ", "pk", fetch=fake_fetch)
        self.assertEqual(len(places), 1)
        self.assertEqual(places[0].label, "Lahore, Punjab, Pakistan")
        self.assertEqual(calls[0][0], GEOCODING_URL)
        self.assertEqual(calls[0][1]["countryCode"], "PK")
        self.assertEqual(calls[0][1]["name"], "Lahore")

    def test_no_matches_and_bad_country(self):
        with self.assertRaises(WeatherError):
            search_places("Nowhere", fetch=lambda *args: {})
        with self.assertRaises(WeatherError):
            search_places("Paris", "France", fetch=lambda *args: self.fail("Unexpected API call"))

    def test_ambiguous_locations_require_selection(self):
        cities = [Place("Springfield", "Illinois", "USA", 39.8, -89.64),
                  Place("Springfield", "Massachusetts", "USA", 42.1, -72.58)]
        with patch("sys.stdin.isatty", return_value=False), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(WeatherError, "--choice"):
                choose_place(cities)
        self.assertEqual(choose_place(cities, 2), cities[1])
        with self.assertRaises(WeatherError):
            choose_place(cities, 0)

    def test_forecast_parameters(self):
        place = Place("Test", "", "", 30, 70)

        def fake_fetch(url, params):
            self.assertEqual(url, FORECAST_URL)
            self.assertEqual(params["forecast_days"], 5)
            self.assertEqual(params["timezone"], "auto")
            self.assertEqual(params["temperature_unit"], "celsius")
            return {"ok": True}

        self.assertEqual(get_forecast(place, 5, fetch=fake_fetch), {"ok": True})

    @patch("weather_agent.urlopen", side_effect=URLError("offline"))
    def test_offline_error(self, _):
        with self.assertRaisesRegex(WeatherError, "try --demo"):
            fetch_json(GEOCODING_URL, {"name": "Lahore"})

    def test_weather_output_handles_missing_values(self):
        place, forecast = demo_weather(2)
        forecast["current"]["temperature_2m"] = None
        result = render_weather(place, forecast, demo=True)
        self.assertIn("OFFLINE DEMO", result)
        self.assertIn("Temperature: unavailable", result)
        self.assertIn("2025-01-02: Light rain", result)
        self.assertEqual(condition(999), "Unknown condition (WMO 999)")
        with self.assertRaises(WeatherError):
            render_weather(place, {})

    def test_actual_cli_entry_point(self):
        script = Path(__file__).with_name("weather_agent.py")
        result = subprocess.run([sys.executable, str(script), "--demo", "--days", "2"],
                                capture_output=True, text=True, check=True)
        self.assertIn("fictional values", result.stdout)
        self.assertIn("2025-01-02", result.stdout)
        self.assertNotIn("2025-01-03", result.stdout)


if __name__ == "__main__":
    unittest.main()
