# SurfAP

## The Plan

SurfAP is a surf condition discovery platform designed to help surfers find locations with conditions that match their experience level and preferred wave conditions. The target user is someone who wants to compare surf conditions across different locations before planning a surfing trip. Users can enter their skill level, preferred wave height, and desired location, then view matching surf spots with forecast information such as wave height, swell period, wetsuit type, and water temperature.

The application will use real marine forecast data from the [Open-Meteo Marine API](https://open-meteo.com/en/docs/marine-weather-api). Focusing on New England states: Massachusetts, Rhode Island, New Hampshire, Maine, and Connecticut. My Python script will retrieve forecast information for a selected group of surf locations and load it into a `surf_forecasts` table. The database will also contain a `surf_spots` table with each location's name, coordinates, region, and break type.

The product will use a SQL query to join `surf_spots` and `surf_forecasts` through their shared `spot_id`. This will allow users to compare forecast conditions across different surf locations and filter results based on their preferences. The application will also use these results to create visual comparisons of forecast conditions.

The AI feature will interpret a user's description of their surfing experience and preferred conditions, then translate it into structured search criteria such as skill level and maximum wave height. These criteria will be used in the SQL query to identify relevant surf locations. AI will make the search easier for users who may not be familiar with specific surf forecasting terminology.

The goal is to create an interactive, easy-to-use platform that combines real-time marine forcast data, database queries, data visualization, and AI to help surfers compare locations and make more informed decisions about where to surf.

## Data sources

- `db/data/surf_spots.csv`: 17 real New England beach/break locations (Massachusetts, Rhode Island, Connecticut, New Hampshire, Maine). Coordinates from the [Open-Meteo Geocoding API](https://open-meteo.com/en/docs/geocoding-api), downloaded 12/5/2026.
- `db/data/surf_forecasts.csv`: real hourly wave height, period, direction, and sea surface temperature forecasts for each spot, from the [Open-Meteo Marine Weather API](https://open-meteo.com/en/docs/marine-weather-api), downloaded 12/9/2026. Wave height is converted from meters to feet in `db/make_data.py`.
- `db/data/weather_forecasts.csv`: real hourly air temperature, weather code (sunny/cloudy/rainy/etc.), and UV index for each spot, from the [Open-Meteo Weather Forecast API](https://open-meteo.com/en/docs/api), downloaded 12/9/2026.
- `db/data/skill_levels.csv`: reference table of the four skill levels (Beginner, Intermediate, Advanced, Expert), their wave face-height range in feet, and the recommended board for each. Written by hand from the assignment's surfer-skill guidelines, not loaded from an API.

## How to use it

1. Open this folder in a terminal.
2. `uv sync`
3. `uv run python db/make_data.py` to fetch fresh forecast data (optional, a copy is already committed in `db/data/`).
4. `uv run python db/build.py` to build `db/database.duckdb`.
5. `uv run marimo run <your-notebook>.py`, with the path to your notebook in place of `<your-notebook>.py`, angle brackets included.
