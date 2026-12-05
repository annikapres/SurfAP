"""Fetches real hourly marine forecasts for the surf spots in surf_spots.csv
and saves them to surf_forecasts.csv. Source: Open-Meteo Marine API
(https://open-meteo.com/en/docs/marine-weather-api), a free public API, no key
required. Run this again whenever you want fresher forecast data.
"""

import csv
from pathlib import Path

import requests

DATA_DIR = Path(__file__).parent / "data"
SPOTS_FILE = DATA_DIR / "surf_spots.csv"
OUT_FILE = DATA_DIR / "surf_forecasts.csv"

MARINE_URL = "https://marine-api.open-meteo.com/v1/marine"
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


def main() -> None:
    spots = read_surf_spots()
    rows = []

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
        print(f"{spot['name']}, {spot['state']}: {len(times)} hourly rows fetched")

    with open(OUT_FILE, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"Total: {len(rows)} rows written to {OUT_FILE}")


if __name__ == "__main__":
    main()
