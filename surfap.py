import marimo

__generated_with = "0.25.1"
app = marimo.App(width="medium", app_title="SurfAP")


@app.cell
def _():
    import marimo as mo
    import duckdb
    import altair as alt
    import polars as pl
    import plotly.graph_objects as go
    import datetime
    from zoneinfo import ZoneInfo
    import json
    import os

    import requests
    from dotenv import load_dotenv

    _ = load_dotenv()  # reads OPENROUTER_API_KEY from .env into the environment

    return ZoneInfo, alt, datetime, duckdb, go, json, mo, os, pl, requests


@app.cell
def _():
    # the 5-color palette: sage, cream, dusty rose, tan, pale olive
    COLORS = {
        "sage": "#B2C7BB",
        "cream": "#EDE9E1",
        "rose": "#DBC5C2",
        "tan": "#DEBF92",
        "olive": "#E2E1A4",
        "text": "#2E3B35",
    }
    return (COLORS,)


@app.cell
def _(COLORS, mo):
    mo.Html(
        f"""
        <style>
        .jump-to-surfboard-info {{
            display:inline-block; margin-top:14px; padding:8px 14px; border:none;
            border-radius:999px; background:{COLORS["text"]}; color:{COLORS["cream"]};
            font-size:14px; cursor:pointer;
        }}
        </style>
        <div style="background: {COLORS["tan"]};
                    border-radius: 24px; padding: 28px 32px; margin-bottom: 4px;">
            <h1 style="margin:0; color:{COLORS["text"]};">SurfAP</h1>
            <p style="margin:8px 0 0; color:{COLORS["text"]}; font-size:16px; max-width: 640px;">
                Find New England surf spots that match <b>your</b> skill level — real forecasts, board picks, and a map of where to go.
            </p>
            <a href="#surfboard-info" class="jump-to-surfboard-info">
                📋 Jump to Surfboard Info
            </a>
        </div>
        """
    )
    return


@app.cell
def _(duckdb):
    con = duckdb.connect("db/database.duckdb", read_only=True)
    return (con,)


@app.cell
def _(con):
    skill_rows = con.execute(
        "SELECT skill_level, min_face_ft, max_face_ft, suggested_board, board_reason FROM skill_levels ORDER BY min_face_ft"
    ).fetchall()

    skill_levels = {}
    for _row in skill_rows:
        skill_levels[_row[0]] = {
            "min_face_ft": _row[1],
            "max_face_ft": _row[2],
            "suggested_board": _row[3],
            "board_reason": _row[4],
        }
    return (skill_levels,)


@app.cell
def _(con):
    state_rows = con.execute("SELECT DISTINCT state FROM surf_spots ORDER BY state").fetchall()
    states = []
    for _row in state_rows:
        states.append(_row[0])
    return (states,)


@app.cell
def _(con):
    all_spot_rows = con.execute(
        "SELECT spot_id, name, state, break_type, latitude, longitude FROM surf_spots"
    ).fetchall()
    all_spots = []
    for _row in all_spot_rows:
        all_spots.append(
            {
                "spot_id": _row[0],
                "name": _row[1],
                "state": _row[2],
                "break_type": _row[3],
                "latitude": _row[4],
                "longitude": _row[5],
            }
        )
    return (all_spots,)


@app.cell
def _(ZoneInfo, all_spots, con, datetime, pl, requests):
    LIVE_MARINE_URL = "https://marine-api.open-meteo.com/v1/marine"
    METERS_TO_FEET_LIVE = 3.28084

    live_fetch_error = None
    live_rows = []
    try:
        # one batched request for every spot's current hour (not the committed CSV),
        # so "current wave height" always reflects right now instead of a fixed fetch date
        live_response = requests.get(
            LIVE_MARINE_URL,
            params={
                "latitude": ",".join(str(_s["latitude"]) for _s in all_spots),
                "longitude": ",".join(str(_s["longitude"]) for _s in all_spots),
                "hourly": "wave_height,wave_period,wave_direction,sea_surface_temperature",
                "forecast_days": 1,
                "timezone": "America/New_York",
            },
            timeout=30,
        )
        live_response.raise_for_status()
        live_results = live_response.json()
        # matches the fetch's timezone=America/New_York, not the server's own clock
        _now_hour = datetime.datetime.now(ZoneInfo("America/New_York")).hour

        for _spot, _result in zip(all_spots, live_results):
            _hourly = _result["hourly"]
            # fall back to the first hour, then lock onto the hour matching right now
            _pick_i = 0
            for _i, _t in enumerate(_hourly["time"]):
                if datetime.datetime.fromisoformat(_t).hour == _now_hour:
                    _pick_i = _i
                    break
            _height_m = _hourly["wave_height"][_pick_i]
            live_rows.append(
                {
                    "spot_id": _spot["spot_id"],
                    "time": _hourly["time"][_pick_i],
                    "wave_height_ft": None if _height_m is None else round(_height_m * METERS_TO_FEET_LIVE, 2),
                    "wave_period_s": _hourly["wave_period"][_pick_i],
                    "wave_direction_deg": _hourly["wave_direction"][_pick_i],
                    "sea_surface_temp_c": _hourly["sea_surface_temperature"][_pick_i],
                }
            )
    except (requests.RequestException, KeyError, ValueError, IndexError) as _live_error:
        live_fetch_error = str(_live_error)

    live_forecasts_df = pl.DataFrame(
        live_rows,
        schema={
            "spot_id": pl.Int64,
            "time": pl.Utf8,
            "wave_height_ft": pl.Float64,
            "wave_period_s": pl.Float64,
            "wave_direction_deg": pl.Float64,
            "sea_surface_temp_c": pl.Float64,
        },
    )
    _ = con.register("live_forecasts", live_forecasts_df)
    return live_fetch_error, live_forecasts_df


@app.cell
def _(live_fetch_error, mo):
    if live_fetch_error:
        mo.output.replace(mo.md(f"⚠️ **Couldn't load live wave data:** {live_fetch_error}. Try reloading the page."))
    return


@app.cell
def _(mo):
    # shared state so the AI step and the skill-level buttons can both set the chosen skill
    get_ai_skill, set_ai_skill = mo.state(None)
    return get_ai_skill, set_ai_skill


@app.cell
def _(COLORS, get_ai_skill, mo):
    # one rounded card per skill level, shown as a single-select radio group
    skill_dropdown = mo.ui.radio(
        options=["Beginner", "Intermediate", "Advanced", "Expert"],
        value=get_ai_skill() or "Beginner",
        inline=True,
    )
    mo.Html(
        f"""
        <style>
        /* hide the native radio circle so each label becomes a plain rounded-rectangle button */
        #skill-cards marimo-radio input[type="radio"] {{
            display: none;
        }}
        #skill-cards marimo-radio label {{
            display: inline-block;
            min-width: 110px;
            text-align: center;
            border-radius: 14px;
            padding: 16px 24px;
            margin: 4px;
            font-weight: 700;
            color: {COLORS["text"]};
            cursor: pointer;
            border: 2px solid transparent;
            opacity: 0.55;
        }}
        /* one color per skill level, in option order */
        #skill-cards marimo-radio label:nth-of-type(1) {{ background: {COLORS["sage"]}; }}
        #skill-cards marimo-radio label:nth-of-type(2) {{ background: {COLORS["olive"]}; }}
        #skill-cards marimo-radio label:nth-of-type(3) {{ background: {COLORS["tan"]}; }}
        #skill-cards marimo-radio label:nth-of-type(4) {{ background: {COLORS["rose"]}; }}
        #skill-cards marimo-radio label:has(input:checked) {{
            opacity: 1;
            border-color: {COLORS["text"]};
        }}
        </style>
        <h2 style="color:{COLORS["text"]}; font-size:28px; margin-bottom:4px;">Choose your surfing level:</h2>
        <div id="skill-cards">{skill_dropdown}</div>
        """
    )
    return (skill_dropdown,)


@app.cell
def _(mo):
    ai_description = mo.ui.text_area(
        placeholder="e.g. I've surfed a handful of times on small, gentle waves and get nervous in anything overhead",
        label="Not sure which skill level you are? Describe your experience:",
        full_width=True,
    )
    ai_run_button = mo.ui.run_button(label="Pick my skill level with AI")
    mo.vstack([ai_description, ai_run_button])
    return ai_description, ai_run_button


@app.cell
def _(ai_description, ai_run_button, json, mo, os, requests, set_ai_skill, skill_levels):
    mo.stop(not ai_run_button.value or len(ai_description.value.strip()) == 0)

    ai_api_key = os.environ.get("OPENROUTER_API_KEY")
    if not ai_api_key:
        mo.output.replace(mo.md("*No `OPENROUTER_API_KEY` found — add it to `.env` to use this feature.*"))
    else:
        # ask the model to translate free text into one of our four skill levels, as JSON
        ai_prompt = (
            "A surfer wrote this description of their experience: "
            f'"{ai_description.value}"\n\n'
            f"Pick the ONE skill level that best matches them from this list: {list(skill_levels.keys())}.\n"
            'Reply with only a JSON object like {"skill_level": "Beginner"}.'
        )
        try:
            ai_reply = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={"Authorization": f"Bearer {ai_api_key}"},
                json={
                    "model": "deepseek/deepseek-v4.1-flash-1017",
                    "messages": [{"role": "user", "content": ai_prompt}],
                    "response_format": {"type": "json_object"},
                },
                timeout=30,
            )
            ai_reply.raise_for_status()
            ai_text = ai_reply.json()["choices"][0]["message"]["content"]
            ai_picked_skill = json.loads(ai_text).get("skill_level")
        except (requests.RequestException, KeyError, ValueError) as ai_error:
            mo.output.replace(mo.md(f"*AI request failed: {ai_error}*"))
        else:
            if ai_picked_skill not in skill_levels:
                mo.output.replace(
                    mo.md(f"*AI replied with an unexpected skill level ({ai_picked_skill!r}) — pick one below instead.*")
                )
            else:
                set_ai_skill(ai_picked_skill)
                mo.output.replace(mo.md(f"**AI picked: {ai_picked_skill}** — selected below. Change it anytime."))
    return


@app.cell
def _(COLORS, mo, skill_dropdown, skill_levels):
    chosen = skill_levels[skill_dropdown.value]
    mo.Html(
        f"""
        <div style="background:{COLORS["sage"]}; border-radius:16px; padding:16px 20px; color:{COLORS["text"]};">
            <b>{skill_dropdown.value}</b> wave range: {chosen["min_face_ft"]}–{chosen["max_face_ft"]} ft face height.<br>
            Suggested board: <b>{chosen["suggested_board"]}</b> — {chosen["board_reason"]}
        </div>
        """
    )
    return (chosen,)


@app.cell
def _(mo, states):
    state_multiselect = mo.ui.multiselect(
        options=states,
        value=states,
        label="States to search",
    )
    state_multiselect
    return (state_multiselect,)


@app.cell
def _(chosen, con, live_forecasts_df, state_multiselect):
    # live_forecasts_df as an argument (unused directly) forces this cell to run after the live fetch
    _ = live_forecasts_df

    if len(state_multiselect.value) == 0:
        matches = []
    else:
        # one "?" per chosen state, so state names stay out of the SQL text
        placeholders = ", ".join("?" for _ in state_multiselect.value)
        query = f"""
            SELECT s.spot_id, s.name, s.state, s.break_type,
                   f.time, f.wave_height_ft, f.wave_period_s, f.sea_surface_temp_c,
                   w.wetsuit_type, w.notes
            FROM surf_spots s
            JOIN live_forecasts f ON s.spot_id = f.spot_id
            JOIN wetsuit_guide w
                ON f.sea_surface_temp_c BETWEEN w.min_temp_c AND w.max_temp_c
            WHERE f.wave_height_ft BETWEEN ? AND ?
              AND s.state IN ({placeholders})
            ORDER BY f.wave_height_ft DESC
        """
        params = [chosen["min_face_ft"], chosen["max_face_ft"]]
        for state in state_multiselect.value:
            params.append(state)
        matches = con.execute(query, params).fetchall()
    return (matches,)


@app.cell
def _(COLORS, matches, mo):
    table_rows = []
    for _row in matches:
        table_rows.append(
            {
                "spot_id": _row[0],
                "name": _row[1],
                "state": _row[2],
                "break_type": _row[3],
                "time": _row[4],
                "wave_height_ft": _row[5],
                "wave_period_s": _row[6],
                "sea_surface_temp_c": _row[7],
                "wetsuit_type": _row[8],
                "wetsuit_notes": _row[9],
            }
        )

    spots_table = mo.ui.table(
        table_rows,
        selection="single",
        label="Matching surf spots (click a row for its 7-day forecast calendar)",
    )
    # same heading size as "Choose your surfing level:", shown above the table
    mo.vstack(
        [
            mo.Html(f'<h2 style="color:{COLORS["text"]}; font-size:28px; margin-bottom:4px;">Select a surf spot to see the forecast:</h2>'),
            spots_table,
        ]
    )
    return spots_table, table_rows


@app.cell
def _(mo, table_rows):
    mo.md(f"""
    **{len(table_rows)}** spot(s) currently match your skill level and states.
    """)
    return


@app.cell
def _(chosen, con, live_forecasts_df, mo, pl, state_multiselect, table_rows):
    # recompute the matching-spot count in polars, as a check against the SQL query above
    _spots_df = con.execute("SELECT spot_id, state FROM surf_spots").pl()
    _forecasts_df = live_forecasts_df.select("spot_id", "wave_height_ft", "sea_surface_temp_c")
    _wetsuit_df = con.execute("SELECT min_temp_c, max_temp_c FROM wetsuit_guide").pl()

    _joined = _forecasts_df.join(_spots_df, on="spot_id")
    _in_range = _joined.filter(
        (pl.col("wave_height_ft") >= chosen["min_face_ft"])
        & (pl.col("wave_height_ft") <= chosen["max_face_ft"])
        & (pl.col("state").is_in(state_multiselect.value))
    )
    # a spot only counts if at least one of its in-range hours also has a matching wetsuit temp range
    _has_wetsuit = _in_range.join(_wetsuit_df, how="cross").filter(
        (pl.col("sea_surface_temp_c") >= pl.col("min_temp_c")) & (pl.col("sea_surface_temp_c") <= pl.col("max_temp_c"))
    )
    polars_count = _has_wetsuit.select("spot_id").unique().height
    sql_count = len(table_rows)

    mo.md(f"""
    **Check:** polars recount of matching spots = **{polars_count}**, SQL query count = **{sql_count}**
    — {"✅ they agree" if polars_count == sql_count else "⚠️ they differ"}.
    """)
    return


@app.cell
def _(all_spots, go, mo, table_rows):
    # brighter, high-contrast marker colors so points stand out against the map tiles
    OTHER_MARKER_COLOR = "#2F6FED"
    REC_MARKER_COLOR = "#FF5A36"

    matched_ids = {_row["spot_id"] for _row in table_rows}

    other_spots = [_s for _s in all_spots if _s["spot_id"] not in matched_ids]
    rec_spots = [_s for _s in all_spots if _s["spot_id"] in matched_ids]

    map_fig = go.Figure()
    map_fig.add_trace(
        go.Scattermap(
            lat=[_s["latitude"] for _s in other_spots],
            lon=[_s["longitude"] for _s in other_spots],
            mode="markers",
            marker=dict(size=13, color=OTHER_MARKER_COLOR),
            text=[f"{_s['name']}, {_s['state']} ({_s['break_type']})" for _s in other_spots],
            hoverinfo="text",
            name="Other spots",
        )
    )
    map_fig.add_trace(
        go.Scattermap(
            lat=[_s["latitude"] for _s in rec_spots],
            lon=[_s["longitude"] for _s in rec_spots],
            mode="markers",
            marker=dict(size=19, color=REC_MARKER_COLOR),
            text=[f"{_s['name']}, {_s['state']} ({_s['break_type']})" for _s in rec_spots],
            hoverinfo="text",
            name="Recommended for you",
        )
    )
    map_fig.update_layout(
        map=dict(style="open-street-map", center=dict(lat=42.4, lon=-71.0), zoom=6.2),
        margin=dict(l=0, r=0, t=40, b=70),
        height=480,
        title="New England surf spots",
        # push the legend down into the bottom margin, past the map's own attribution text
        legend=dict(orientation="h", yanchor="top", y=-0.12, xanchor="left", x=0),
    )
    # extra bottom margin so the legend strip doesn't overlap the chart that follows
    mo.Html(f"<div style='margin-bottom:32px;'>{mo.ui.plotly(map_fig)}</div>")
    return


@app.cell
def _(mo, spots_table):
    if len(spots_table.value) == 0:
        mo.output.replace(mo.md("*Click a row in the table below to see its weather and 7-day forecast calendar.*"))
    return


@app.cell
def _(COLORS, alt, mo, pl, table_rows):
    if len(table_rows) == 0:
        mo.output.replace(mo.md("*No spots match — try widening your states or skill level.*"))
    else:
        bar = (
            alt.Chart(pl.DataFrame(table_rows))
            .mark_bar(color=COLORS["tan"])
            .encode(
                x=alt.X("name:N", sort="-y", title="Surf Spot"),
                y=alt.Y("wave_height_ft:Q", title="Current Wave Height (ft)"),
                tooltip=["name", "state", "wave_height_ft", "wave_period_s"],
            )
            .properties(title="Current Wave Height by Spot")
        )
        mo.output.replace(mo.ui.altair_chart(bar))
    return


@app.cell
def _(COLORS, mo, spots_table, table_rows):
    if len(spots_table.value) == 0:
        mo.output.replace(mo.md(""))
    else:
        _spot_id = spots_table.value[0]["spot_id"]
        _row = next(_r for _r in table_rows if _r["spot_id"] == _spot_id)
        # same heading size as "Choose your surfing level:"
        mo.output.replace(
            mo.Html(
                f'<h2 style="color:{COLORS["text"]}; font-size:28px; margin-bottom:4px;">'
                f'Forecast for {_row["name"]}, {_row["state"]}</h2>'
            )
        )
    return


@app.cell
def _(COLORS, ZoneInfo, con, datetime, mo, requests, spots_table, table_rows):
    # WMO weather codes grouped into a simple label + icon (https://open-meteo.com/en/docs#weathervariables)
    WEATHER_ICONS = {
        0: ("Sunny", "\u2600\ufe0f"),
        1: ("Mostly sunny", "\U0001F324\ufe0f"),
        2: ("Partly cloudy", "\u26c5"),
        3: ("Cloudy", "\u2601\ufe0f"),
        45: ("Foggy", "\U0001F32B\ufe0f"),
        48: ("Foggy", "\U0001F32B\ufe0f"),
    }
    for _code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82):
        WEATHER_ICONS[_code] = ("Rainy", "\U0001F327\ufe0f")
    for _code in (71, 73, 75, 77, 85, 86):
        WEATHER_ICONS[_code] = ("Snowy", "\U0001F328\ufe0f")
    for _code in (95, 96, 99):
        WEATHER_ICONS[_code] = ("Stormy", "\u26c8\ufe0f")

    WEATHER_URL = "https://api.open-meteo.com/v1/forecast"

    if len(spots_table.value) == 0:
        mo.output.replace(mo.md(""))
    else:
        weather_spot_id = spots_table.value[0]["spot_id"]
        weather_name = spots_table.value[0]["name"]

        weather_lat, weather_lon = con.execute(
            "SELECT latitude, longitude FROM surf_spots WHERE spot_id = ?",
            [weather_spot_id],
        ).fetchone()

        # the fetch below uses timezone=America/New_York, so "today"/"now" must match that zone,
        # not the server's own clock (which may already be a different day in UTC)
        weather_now = datetime.datetime.now(ZoneInfo("America/New_York"))
        weather_today = weather_now.date()
        now_hour = weather_now.hour

        weather_error = None
        current_temp = None
        current_code = None
        uv_high = None
        try:
            # live call (not the committed CSV) so "today" always has data, no matter when the page loads
            weather_response = requests.get(
                WEATHER_URL,
                params={
                    "latitude": weather_lat,
                    "longitude": weather_lon,
                    "hourly": "temperature_2m,weather_code,uv_index",
                    "temperature_unit": "fahrenheit",
                    "forecast_days": 1,
                    "timezone": "America/New_York",
                },
                timeout=30,
            )
            weather_response.raise_for_status()
            w_hourly = weather_response.json()["hourly"]

            for w_i, w_time_str in enumerate(w_hourly["time"]):
                w_time = datetime.datetime.fromisoformat(w_time_str)
                if w_time.date() != weather_today:
                    continue
                w_uv = w_hourly["uv_index"][w_i]
                if uv_high is None or (w_uv is not None and w_uv > uv_high):
                    uv_high = w_uv
                # fall back to the day's first hour, then lock onto the hour matching right now
                if current_temp is None or w_time.hour == now_hour:
                    current_temp = w_hourly["temperature_2m"][w_i]
                    current_code = w_hourly["weather_code"][w_i]
        except (requests.RequestException, KeyError, ValueError) as weather_fetch_error:
            weather_error = str(weather_fetch_error)

        label, icon = WEATHER_ICONS.get(current_code, ("Unknown", "\u2753"))
        uv_display = "n/a" if uv_high is None else round(uv_high, 1)
        temp_display = "n/a" if current_temp is None else round(current_temp)
        if weather_error:
            label = "Unavailable"
            icon = "\u26a0\ufe0f"

        # water temp and wetsuit come from the row already matched for this spot
        water_row = next(_r for _r in table_rows if _r["spot_id"] == weather_spot_id)
        water_temp_f = water_row["sea_surface_temp_c"] * 9 / 5 + 32
        wetsuit_type = water_row["wetsuit_type"]
        wetsuit_notes = water_row["wetsuit_notes"]

        mo.output.replace(
            mo.Html(
                f"""
                <div style="display:flex; gap:16px; flex-wrap:wrap;">
                    <div style="border:2px solid {COLORS['text']}; border-radius:16px; padding:14px 18px;
                                margin:8px 0; max-width:260px; background:{COLORS['cream']};">
                        <div style="font-size:12px; letter-spacing:1px; color:{COLORS['text']}; text-transform:uppercase;">
                            Weather \u2014 {weather_name}
                        </div>
                        <div style="display:flex; align-items:center; gap:10px; margin:8px 0;">
                            <span style="font-size:28px;">{icon}</span>
                            <span style="font-size:28px; font-weight:700; color:{COLORS['text']};">{temp_display}\u00b0F</span>
                        </div>
                        <div style="font-size:14px; color:{COLORS['text']};">{label}</div>
                        <div style="font-size:13px; color:{COLORS['text']}; margin-top:6px;">
                            UV index high today: <b>{uv_display}</b>
                        </div>
                    </div>
                    <div style="border:2px solid {COLORS['text']}; border-radius:16px; padding:14px 18px;
                                margin:8px 0; max-width:260px; background:{COLORS['cream']};">
                        <div style="font-size:12px; letter-spacing:1px; color:{COLORS['text']}; text-transform:uppercase;">
                            Water temperature
                        </div>
                        <div style="display:flex; align-items:center; gap:10px; margin:8px 0;">
                            <span style="font-size:28px;">\U0001F4A7</span>
                            <span style="font-size:28px; font-weight:700; color:{COLORS['text']};">{round(water_temp_f)}\u00b0F</span>
                        </div>
                        <div style="font-size:14px; color:{COLORS['text']};">{wetsuit_type}</div>
                        <div style="font-size:12px; color:{COLORS['text']}; margin-top:6px;">{wetsuit_notes}</div>
                    </div>
                </div>
                """
            )
        )
    return


@app.cell
def _(COLORS, ZoneInfo, chosen, con, datetime, mo, requests, skill_dropdown, spots_table):
    WEEKDAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    MARINE_URL = "https://marine-api.open-meteo.com/v1/marine"
    METERS_TO_FEET = 3.28084

    if len(spots_table.value) == 0:
        mo.output.replace(mo.md(""))
    else:
        selected_spot_id = spots_table.value[0]["spot_id"]
        selected_name = spots_table.value[0]["name"]

        spot_lat, spot_lon = con.execute(
            "SELECT latitude, longitude FROM surf_spots WHERE spot_id = ?",
            [selected_spot_id],
        ).fetchone()

        marine_error = None
        days_dict = {}
        day_order = []
        try:
            # live call (not the committed CSV) so the calendar always starts from today, not a fixed fetch date
            marine_response = requests.get(
                MARINE_URL,
                params={
                    "latitude": spot_lat,
                    "longitude": spot_lon,
                    "hourly": "wave_height,wave_direction",
                    "forecast_days": 7,
                    "timezone": "America/New_York",
                },
                timeout=30,
            )
            marine_response.raise_for_status()
            hourly = marine_response.json()["hourly"]

            # group the hourly rows into one dict of hour -> (height_ft, direction) per calendar day
            for cal_i, cal_time_str in enumerate(hourly["time"]):
                cal_time = datetime.datetime.fromisoformat(cal_time_str)
                day_key = cal_time.date()
                if day_key not in days_dict:
                    days_dict[day_key] = {}
                    day_order.append(day_key)
                height_m = hourly["wave_height"][cal_i]
                height_ft = None if height_m is None else height_m * METERS_TO_FEET
                days_dict[day_key][cal_time.hour] = (height_ft, hourly["wave_direction"][cal_i])
        except (requests.RequestException, KeyError, ValueError) as marine_fetch_error:
            marine_error = str(marine_fetch_error)

        # matches the fetch's timezone=America/New_York, not the server's own clock
        today = datetime.datetime.now(ZoneInfo("America/New_York")).date()
        min_face = chosen["min_face_ft"]
        max_face = chosen["max_face_ft"]

        # drop any day that's already passed, so "Today" is always the first card
        day_order = [day_key for day_key in day_order if day_key >= today]

        day_cards_html = ""
        for day_key in [] if marine_error else day_order:
            day_hours = days_dict[day_key]

            heights = []
            for hour in range(24):
                if hour in day_hours and day_hours[hour][0] is not None:
                    heights.append(day_hours[hour][0])

            if len(heights) == 0:
                height_label = "No data"
            else:
                min_height = min(heights)
                max_height = max(heights)
                if max_height < 1:
                    height_label = "Flat"
                else:
                    height_label = f"{int(min_height)}-{int(max_height) + 1}ft"
                    if max_height >= 6:
                        height_label += "+"

            day_diff = (day_key - today).days
            if day_diff == 0:
                day_name = "Today"
            elif day_diff == 1:
                day_name = "Tomorrow"
            else:
                day_name = f"{WEEKDAY_NAMES[day_key.weekday()]}, {day_key.month}/{day_key.day}"

            # three arrows per day, each rotated with CSS to point the way the swell is coming from
            arrows_html = ""
            for target_hour in (8, 13, 18):
                if target_hour in day_hours:
                    direction_deg = day_hours[target_hour][1]
                else:
                    direction_deg = 0
                arrows_html += (
                    f'<span style="display:inline-block; transform: rotate({direction_deg}deg); '
                    f'margin: 0 3px; font-size:16px;">\u2191</span>'
                )

            # one dot every 3 hours, colored by how the forecast height compares to the chosen skill level's range
            dots_html = ""
            for hour in range(0, 24, 3):
                if hour in day_hours and day_hours[hour][0] is not None:
                    height_ft = day_hours[hour][0]
                else:
                    height_ft = None

                if height_ft is None:
                    dot_color = COLORS["sage"]
                elif height_ft < min_face * 0.5:
                    dot_color = "#E85D75"
                elif height_ft < min_face:
                    dot_color = "#FF9F40"
                elif height_ft <= max_face:
                    dot_color = "#4CAF50"
                else:
                    dot_color = "#FFD93D"
                dots_html += (
                    f'<span style="display:inline-block; width:16px; height:6px; border-radius:3px; '
                    f'background:{dot_color}; margin:1px;"></span>'
                )

            if day_diff <= 1:
                border_style = f"border: 2px solid {COLORS['text']};"
            else:
                border_style = f"border: 1px solid {COLORS['sage']};"

            day_cards_html += f"""
            <div style="{border_style} border-radius:16px; padding:12px 14px; margin:4px;
                        min-width:120px; text-align:center; background:{COLORS['cream']};">
                <div style="font-size:13px; color:{COLORS['text']};">{day_name}</div>
                <div style="font-size:20px; font-weight:700; color:{COLORS['text']}; margin:4px 0;">{height_label}</div>
                <div>{arrows_html}</div>
                <div style="margin-top:8px;">{dots_html}</div>
            </div>
            """

        if marine_error:
            mo.output.replace(mo.md(f"⚠️ Couldn't load the live forecast for {selected_name}: {marine_error}"))
        else:
            mo.output.replace(
                mo.Html(
                    f"""
                    <h3 style="color:{COLORS['text']};">7-day forecast — {selected_name}</h3>
                    <p style="font-size:12px; color:{COLORS['text']};">
                        Dots show each 3-hour block's wave height vs. your {skill_dropdown.value} range
                        (<span style="color:#4CAF50;">green</span> = in range,
                        <span style="color:#FFD93D;">yellow</span> = bigger,
                        <span style="color:#FF9F40;">orange</span> = a little small,
                        <span style="color:#E85D75;">red</span> = too small).
                    </p>
                    <div style="display:flex; overflow-x:auto; padding-bottom:8px;">{day_cards_html}</div>
                    """
                )
            )
    return


@app.cell
def _(mo):
    mo.md("""
    ## Surfboard Info

    **Types of boards**

    - Shortboard (5'6"–6'4"): agile, for experienced surfers, quick turns and airs.
    - Longboard (9'+): stable, easy paddling — great for beginners or classic style.
    - Fish: short and wide, floaty and maneuverable in small waves.
    - Funboard/midlength (7'–8'6"): blends short- and longboard traits, wide range of riders.
    - Gun: long and narrow, built for big-wave conditions.

    **Sizing by skill level**

    - Beginner: board ~3 ft taller than you, high volume (50+ L) for stability.
    - Intermediate: size down to near your own height.
    - Advanced: several inches shorter than you, less volume for sharper turns.

    **Best board by skill level**

    - Beginner: longboard or funboard.
    - Intermediate: shorter funboard or fish.
    - Advanced: shortboard, performance fish, or gun — depends on style and local waves.

    **Best board by goal**

    - Casual riding: midlength or longboard.
    - Progression/performance: shortboard.
    - Versatility: fish or hybrid.

    **Materials**

    - PU: traditional, lively feel, easy to repair.
    - Epoxy/EPS: lighter, more buoyant, more durable, pricier.
    - Soft-top: safe, durable, affordable — good for beginners.
    - Eco-friendly: some brands use recycled or plant-based materials.
    """)
    return


if __name__ == "__main__":
    app.run()
