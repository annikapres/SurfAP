# SurfAP

## The Plan

SurfAP is a surf condition discovery platform designed to help surfers find locations with conditions that match their experience level and preferred wave conditions. The target user is someone who wants to compare surf conditions across different locations before planning a surfing trip. Users can enter their skill level, preferred wave height, and desired location, then view matching surf spots with forecast information such as wave height, swell period, wetsuit type, and water temperature.

The application will use real marine forecast data from the [Open-Meteo Marine API](https://open-meteo.com/en/docs/marine-weather-api). Focusing on New England states: Massachusetts, Rhode Island, New Hampshire, Maine, and Connecticut. My Python script will retrieve forecast information for a selected group of surf locations and load it into a `surf_forecasts` table. The database will also contain a `surf_spots` table with each location's name, coordinates, region, and break type.

The product will use a SQL query to join `surf_spots` and `surf_forecasts` through their shared `spot_id`. This will allow users to compare forecast conditions across different surf locations and filter results based on their preferences. The application will also use these results to create visual comparisons of forecast conditions.

The AI feature will interpret a user's description of their surfing experience and preferred conditions, then translate it into structured search criteria such as skill level and maximum wave height. These criteria will be used in the SQL query to identify relevant surf locations. AI will make the search easier for users who may not be familiar with specific surf forecasting terminology.

The goal is to create an interactive, easy-to-use platform that combines real-time marine forcast data, database queries, data visualization, and AI to help surfers compare locations and make more informed decisions about where to surf.

## 1. Who it's for and how it works

**Who will use it:** a surfer planning a trip to the New England coast, picking a spot that matches
their skill level and the current conditions. The person outside this course trying it is a friend
who surfs casually and doesn't know the area's break names or forecast jargon.

**What they choose or type, and what they see:** they either click a skill-level card (Beginner
through Expert) or type a free-text description of their experience and let the AI step pick a
level for them. They can also pick which states to search. They then see a table of matching surf
spots, a map, a bar chart of current wave heights, and — after clicking a row — that spot's weather,
and water temperature/wetsuit recommendation.

**Which data is real:** `surf_spots`, `skill_levels`, and `wetsuit_guide` are tables in
`db/database.duckdb` (`skill_levels` and `wetsuit_guide` are reference tables I wrote by hand;
`surf_spots` is real location data — see Data sources below). Wave height, wave period, wave
direction, sea surface temperature, air temperature, sky condition, and UV index are **not** read
from a stored table — they're fetched live from Open-Meteo every time the app runs, so the numbers
are always for right now, not a one-time download. (`db/data/surf_forecasts.csv` and
`weather_forecasts.csv` are an older snapshot, no longer used by the live app — see Data sources.)

**Which tables the answer comes from:** the main query joins three things — `surf_spots` (name,
state, coordinates), `live_forecasts` (a live-fetched view of wave height, period, water temp — not
a stored table), and `wetsuit_guide` (recommended wetsuit for that water temperature) — connecting
`surf_spots` to `live_forecasts` on `spot_id`, and `live_forecasts` to `wetsuit_guide` on a
`sea_surface_temp_c BETWEEN` range match.

**What the AI step does:** it reads the surfer's free-text description and returns the one skill
level that best fits, so someone who doesn't know surf terms still gets routed to the right
wave-height filter instead of having to guess a label themselves.

## Data sources

- `db/data/surf_spots.csv`: 17 real New England beach/break locations (Massachusetts, Rhode Island, Connecticut, New Hampshire, Maine). Coordinates from the [Open-Meteo Geocoding API](https://open-meteo.com/en/docs/geocoding-api), downloaded 12/5/2026. Loaded into the `surf_spots` table and used by the app both for the map and to look up each spot's coordinates before a live forecast fetch.
- `db/data/skill_levels.csv`: reference table of the four skill levels (Beginner, Intermediate, Advanced, Expert), their wave face-height range in feet, and the recommended board for each. Written by hand from the assignment's surfer-skill guidelines, not loaded from an API.
- `db/data/wetsuit_guide.csv`: reference table matching sea surface temperature ranges to a wetsuit recommendation. Written by hand.
- **Live data (not stored in a CSV or table):** every time the app runs, it calls the [Open-Meteo Marine Weather API](https://open-meteo.com/en/docs/marine-weather-api) and the [Open-Meteo Weather Forecast API](https://open-meteo.com/en/docs/api) directly for each spot's current wave height, wave period, wave direction, sea surface temperature, air temperature, sky condition, and UV index, plus the next 7 days for the forecast calendar. This is why the numbers you see always match today's real conditions, no matter when you open the site.
- `db/data/surf_forecasts.csv` and `db/data/weather_forecasts.csv`: an earlier one-time download (12/9/2026) of the same Open-Meteo fields, fetched by `db/make_data.py`. The app no longer reads these — they're kept as a record of the original static-data approach before I switched the app to live fetching (see "Going further" below).

## 2. How to use it

Live product: https://surfap.onrender.com/ 
Walkthrough Video: https://app.vidcast.io/share/650dfd8b-d350-4d66-82ed-ac7cc5590f83 

1. Open this folder in a terminal.
2. `uv sync`
3. Add `OPENROUTER_API_KEY=<your key>` to a `.env` file in this folder (needed for the AI skill-level step).
4. `uv run python db/build.py` to build `db/database.duckdb` from `surf_spots.csv`, `skill_levels.csv`, and `wetsuit_guide.csv` (the three reference tables; wave/weather data is fetched live, not from a CSV).
5. `uv run marimo run surfap.py`

Needs an internet connection every time it runs — the wave height, wave period, water temperature,
air temperature, and UV index you see are fetched live from Open-Meteo on each page load (all
spots at once) and again for the 7-day calendar/weather card when you click a spot, not read from a
fixed file. (`db/make_data.py` still exists and can be re-run to refresh the old `db/data/surf_forecasts.csv`/`weather_forecasts.csv` snapshot, but the live app itself no longer reads those files.)

This is for a surfer living in New England or planning a trip, who wants to find a spot matching their skill level and see the current conditions, without having to know specific break names or forecast jargon themselves. 

## 3. The person who tried it

Sent it to my cousin who lives in Sterling, MA. He is an intermediate level surfer. He has different kinds of surfboards: a short board, 8 ft, and multiple styles of wetsuits. He was wondering where would be a good spot for him to surf this coming weekend, which board and wetsuit he should use. The website recommended: Intermediate wave range: 3–6 ft face height. Suggested board: Funboard / mid-length / fish — Versatility as skills develop He decided to go with Biddeford, ME on Saturday, 12/12. The waves get up to 4 ft, so he can use his 8ft board. SurfAP also recommended 4/3mm or 5/4mm full suit (hooded for colder spots) and 3-5mm booties with optional gloves. He liked how the website was not overwhelming with beach locations, other websites show every beach, with many never having waves. This website had already picked out well reviewed, surf spots making it easier to decide.

## 4. How I know these numbers are right

The number of matching spots shown above the map (from the SQL join) is recomputed independently in
polars, in the cell right below it in `surfap.py` (the one starting `def _(chosen, con,
live_forecasts_df, mo, pl, state_multiselect, table_rows):`). It re-joins the same live-fetched
wave/temperature data to `surf_spots` and `wetsuit_guide` using the same skill-level and state
filters, counts the distinct matching spots with polars instead of SQL, and prints both counts side
by side with a ✅/⚠️ so you can see at a glance whether they agree. Because the underlying data is
live, this count changes as conditions change — running it with the default Beginner/all-states
selection currently shows both counts agreeing (check the ✅ under the map on the live site).

## 5. My SQL join and my AI step

**The SQL join** — in the cell starting `def _(chosen, con, live_forecasts_df, state_multiselect):`
in `surfap.py`: it joins `surf_spots` to `live_forecasts` on `spot_id` (to get each spot's current
wave height), then joins the result to `wetsuit_guide` by matching `sea_surface_temp_c` into a
`BETWEEN min_temp_c AND max_temp_c` range (to attach the right wetsuit recommendation for that water
temperature). `live_forecasts` isn't a stored table — it's a polars DataFrame built one cell earlier
(`def _(all_spots, con, datetime, pl, requests):`) from a single live Open-Meteo request for every
spot's current conditions, then registered with DuckDB so it can be queried with regular SQL. The
chosen skill level's wave-height range and the picked states are passed in as `?` parameters, never
as raw text in the query.

**The AI step** — in the cell starting `def _(ai_description, ai_run_button, json, mo, os, requests,
set_ai_skill, skill_levels):` in `surfap.py`: it takes the surfer's free-text description, sends it
to `deepseek/deepseek-v4.1-flash-1017` through OpenRouter asking for the one best-matching skill
level as JSON, and — if the reply is one of the four valid levels — uses `set_ai_skill` to make that
level the pre-selected button, which then drives the SQL join's wave-height filter above.

## 6. The verification question

I typed this into the AI description box (the cell starting `def _(ai_description, ai_run_button,
json, mo, os, requests, set_ai_skill, skill_levels):` in `surfap.py`): *"I've been surfing for about
10 years, I can duck dive fine and read a lineup, but I'm not chasing huge Nazare-style swells or
anything like that. I just want solid, fun waves with some real power."*

The AI replied **Intermediate**. I didn't just accept that — I checked it against the wording in
`db/data/skill_levels.csv` itself. The Advanced row's own description is *"requiring solid duck
diving, spot knowledge, and controlled maneuvers"* — almost the exact two skills (duck diving,
reading a lineup) my test description called out. Intermediate's description is about *"catching
unbroken waves consistently, trimming, and starting to link turns,"* nothing about duck diving or
lineup-reading. So I think Advanced was the better fit here, and the AI picked one level too low.

This is a judgment call rather than a clear-cut error — "not chasing huge swells" could read as
ruling out Expert rather than confirming Advanced — but given the skill mentions it lined up with
Advanced's own wording, I'd call this a miss. I re-ran it with a plainer beginner description
("surfed a handful of times, nervous in anything overhead") and it correctly picked Beginner, so the
feature isn't broken, it just struggles on borderline/experienced descriptions like the one above.

## 7. Going further

I added the surf forecast for the upcoming days — originally `db/make_data.py` only pulled a
certain number of days of forecast, and only wave height. I changed the Open-Meteo requests to
`forecast_days: 7` for both the marine and weather APIs, so the 7-day forecast calendar has a full
week of real data instead of just a few days, and pulled in more than wave height (period, direction,
sea surface temp, air temp, sky condition, UV index) for each day.

I then found a problem with that approach: `db/make_data.py` only fetches once, so the committed
`surf_forecasts.csv`/`weather_forecasts.csv` stay pinned to whatever day I happened to download
them (12/9/2026). A few days later, "today's" conditions, the weather card, and the 7-day calendar
were all quietly showing old or missing data because the file's dates had fallen out of range. I
fixed this by switching the app to call Open-Meteo live instead of reading those CSVs: one batched
request for all 17 spots' current conditions (cached for the session, used by the table/map/chart),
plus a live per-spot request for the weather card and the 7-day calendar whenever you click a row.
Now the site always reflects real current and upcoming conditions no matter what day it's opened,
instead of a one-time snapshot.
