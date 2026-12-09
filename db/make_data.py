"""Fetches real hourly marine and weather forecasts for the surf spots in
surf_spots.csv and saves them to surf_forecasts.csv and weather_forecasts.csv.
Sources: Open-Meteo Marine API (https://open-meteo.com/en/docs/marine-weather-api)
and Open-Meteo Weather Forecast API (https://open-meteo.com/en/docs/api), both
free public APIs, no key required. Run this again whenever you want fresher
forecast data.
"""

import csv
from pathlib import Path

import requests

DATA_DIR = Path(__file__).parent / "data"
SPOTS_FILE = DATA_DIR / "surf_spots.csv"
OUT_FILE = DATA_DIR / "surf_forecasts.csv"
WEATHER_OUT_FILE = DATA_DIR / "weather_forecasts.csv"

MARINE_URL = "https://marine-api.open-meteo.com/v1/marine"
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
METERS_TO_FEET = 3.28084


def read_surf_spots() -> list[dict]:
    with open(SPOTS_FILE, newline="") as f:
        return list(csv.DictReader(f))


def fetch_forecast(latitude: str, longitude: str) -> dict:
    # one 7-day hourly forecast per spot, in meters/seconds/degrees (metric default)
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": "wave_height,wave_period,wave_direction,sea_surface_temperature",
        "forecast_days": 7,
        "timezone": "America/New_York",
    }
    response = requests.get(MARINE_URL, params=params, timeout=30)
    response.raise_for_status()
    return response.json()["hourly"]


def fetch_weather(latitude: str, longitude: str) -> dict:
    # air temperature (F), sky condition code, and UV index, hourly for 7 days
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": "temperature_2m,weather_code,uv_index",
        "temperature_unit": "fahrenheit",
        "forecast_days": 7,
        "timezone": "America/New_York",
    }
    response = requests.get(WEATHER_URL, params=params, timeout=30)
    response.raise_for_status()
    return response.json()["hourly"]


def main() -> None:
    spots = read_surf_spots()
    rows = []
    weather_rows = []

    for spot in spots:
        hourly = fetch_forecast(spot["latitude"], spot["longitude"])
        times = hourly["time"]
        wave_height_m = hourly["wave_height"]
        wave_period_s = hourly["wave_period"]
        wave_direction_deg = hourly["wave_direction"]
        sea_surface_temp_c = hourly["sea_surface_temperature"]

        for i, time in enumerate(times):
            height_m = wave_height_m[i]
            rows.append(
                {
                    "spot_id": spot["spot_id"],
                    "time": time,
                    "wave_height_ft": None if height_m is None else round(height_m * METERS_TO_FEET, 2),
                    "wave_period_s": wave_period_s[i],
                    "wave_direction_deg": wave_direction_deg[i],
                    "sea_surface_temp_c": sea_surface_temp_c[i],
                }
            )
        print(f"{spot['name']}, {spot['state']}: {len(times)} hourly marine rows fetched")

        weather = fetch_weather(spot["latitude"], spot["longitude"])
        w_times = weather["time"]
        temp_f = weather["temperature_2m"]
        weather_code = weather["weather_code"]
        uv_index = weather["uv_index"]

        for i, time in enumerate(w_times):
            weather_rows.append(
                {
                    "spot_id": spot["spot_id"],
                    "time": time,
                    "air_temp_f": temp_f[i],
                    "weather_code": weather_code[i],
                    "uv_index": uv_index[i],
                }
            )
        print(f"{spot['name']}, {spot['state']}: {len(w_times)} hourly weather rows fetched")

    with open(OUT_FILE, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Total: {len(rows)} rows written to {OUT_FILE}")

    with open(WEATHER_OUT_FILE, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(weather_rows[0].keys()))
        writer.writeheader()
        writer.writerows(weather_rows)
    print(f"Total: {len(weather_rows)} rows written to {WEATHER_OUT_FILE}")


if __name__ == "__main__":
    main()
