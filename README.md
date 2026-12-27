# Weather Agent

A small practical Python project that translates a city name into a weather report. It queries the Open-Meteo geocoding and weather APIs, then shows the current model-estimated weather and a 1–7 day forecast. No account, paid API, API key, or third-party Python package is needed for educational use.

## Getting started

Requirements: Python 3.10+ and an internet connection for live mode. Open a terminal in this repository and run:

```bash
python weather_agent.py --demo
python weather_agent.py Lahore --country PK
python weather_agent.py "New York" --country US --days 5
```

If your system uses `python3`, substitute that command for `python`.

City names can refer to more than one location. The CLI lists candidates and prompts you to choose a number; in non-interactive environments, rerun with `--choice NUMBER` using the displayed list. The optional `--country` filter is a two-letter country code.

```bash
python weather_agent.py Springfield --country US
python weather_agent.py Springfield --country US --choice 2
```

Offline mode (`--demo`) uses deliberately fictional example values and does not contact any external service; it is not a weather prediction for the present day.

## What the program reports

- Resolved city, region, country and coordinates
- Local time and timezone
- Current temperature, apparent temperature, humidity, wind speed and weather condition
- Daily minimum/maximum temperatures and maximum precipitation probability
- Explicit error messages for unavailable services, invalid inputs and unknown locations

## Implementation

1. Geocode the requested city and display possible matches.
2. Request a forecast using the chosen latitude and longitude.
3. Translate WMO weather codes into readable conditions.
4. Format the result with standardized °C and km/h units.

The program is an API-based assistant, not a locally trained neural network. Open-Meteo provides forecast model estimates; it is not a weather station reporting direct observations. No data is stored, and the city query/coordinates are sent to the external API when using live mode.

## Tests

```bash
python -m unittest -v
```

Tests cover geocoding queries, ambiguous city selection, invalid inputs, forecast requests, offline behavior, missing data, and the actual offline CLI entry point. Most tests use controlled fixtures or mocked responses, rather than requiring live internet. Weather forecasts change, so no accuracy score or live result is guaranteed.

## Free service and attribution

This educational project uses the non-commercial Open-Meteo API. Live API access is subject to the provider's published usage limits, terms, and availability. Commercial use or higher usage requires checking the provider's terms first.

- [Open-Meteo Weather Forecast API](https://open-meteo.com/en/docs)
- [Open-Meteo Geocoding API](https://open-meteo.com/en/docs/geocoding-api)
- [Open-Meteo Terms of Use](https://open-meteo.com/en/terms)
- [Open-Meteo](https://open-meteo.com/) weather data under CC BY 4.0; [GeoNames](https://www.geonames.org/) location data.

Forecasts are informational only; use your local meteorological service for official warnings and safety-critical weather decisions.
