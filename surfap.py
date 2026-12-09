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

    return alt, datetime, duckdb, go, mo, pl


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
        <div style="background: linear-gradient(135deg, {COLORS["sage"]} 0%, {COLORS["olive"]} 100%);
                    border-radius: 24px; padding: 28px 32px; margin-bottom: 4px;">
            <h1 style="margin:0; color:{COLORS["text"]};">🌊 SurfAP</h1>
            <p style="margin:8px 0 0; color:{COLORS["text"]}; font-size:16px; max-width: 640px;">
                Find New England surf spots that match <b>your</b> skill level —
                real forecasts, board picks, and a map of where to go.
            </p>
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
def _(COLORS, mo):
    # one rounded card per skill level, shown as a single-select radio group
    skill_dropdown = mo.ui.radio(
        options=["Beginner", "Intermediate", "Advanced", "Expert"],
        value="Beginner",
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
        <div id="skill-cards">{skill_dropdown}</div>
        """
    )
    return (skill_dropdown,)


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
def _(COLORS, mo, skill_dropdown, skill_levels):
    chosen = skill_levels[skill_dropdown.value]
    mo.Html(
        f"""
        <div style="background:{COLORS["rose"]}; border-radius:16px; padding:16px 20px; color:{COLORS["text"]};">
            <b>{skill_dropdown.value}</b> wave range: {chosen["min_face_ft"]}–{chosen["max_face_ft"]} ft face height.<br>
            Suggested board: <b>{chosen["suggested_board"]}</b> — {chosen["board_reason"]}
        </div>
        """
    )
    return (chosen,)


@app.cell
def _(chosen, con, state_multiselect):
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
            JOIN surf_forecasts f ON s.spot_id = f.spot_id
            JOIN wetsuit_guide w
                ON f.sea_surface_temp_c BETWEEN w.min_temp_c AND w.max_temp_c
            WHERE f.wave_height_ft BETWEEN ? AND ?
              AND s.state IN ({placeholders})
            QUALIFY row_number() OVER (PARTITION BY s.spot_id ORDER BY f.time) = 1
            ORDER BY f.wave_height_ft DESC
        """
        params = [chosen["min_face_ft"], chosen["max_face_ft"]]
        for state in state_multiselect.value:
            params.append(state)
        matches = con.execute(query, params).fetchall()
    return (matches,)


@app.cell
def _(matches, mo):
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
    spots_table
    return spots_table, table_rows


@app.cell
def _(mo, table_rows):
    mo.md(f"""
    **{len(table_rows)}** spot(s) currently match your skill level and states.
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
        margin=dict(l=0, r=0, t=40, b=0),
        height=480,
        title="New England surf spots",
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    mo.ui.plotly(map_fig)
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
                x=alt.X("name:N", sort="-y", title="Surf spot"),
                y=alt.Y("wave_height_ft:Q", title="Current wave height (ft)"),
                tooltip=["name", "state", "wave_height_ft", "wave_period_s"],
            )
            .properties(title="Current wave height by spot")
        )
        mo.output.replace(mo.ui.altair_chart(bar))
    return


@app.cell
def _(COLORS, chosen, con, datetime, mo, skill_dropdown, spots_table):
    WEEKDAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

    if len(spots_table.value) == 0:
        mo.output.replace(mo.md("*Click a row above to see its 7-day forecast calendar.*"))
    else:
        selected_spot_id = spots_table.value[0]["spot_id"]
        selected_name = spots_table.value[0]["name"]

        cal_rows = con.execute(
            "SELECT time, wave_height_ft, wave_direction_deg FROM surf_forecasts WHERE spot_id = ? ORDER BY time",
            [selected_spot_id],
        ).fetchall()

        # group the hourly rows into one dict of hour -> (height, direction) per calendar day
        days_dict = {}
        day_order = []
        for cal_row in cal_rows:
            day_key = cal_row[0].date()
            if day_key not in days_dict:
                days_dict[day_key] = {}
                day_order.append(day_key)
            days_dict[day_key][cal_row[0].hour] = (cal_row[1], cal_row[2])

        today = datetime.date.today()
        min_face = chosen["min_face_ft"]
        max_face = chosen["max_face_ft"]

        day_cards_html = ""
        for day_key in day_order:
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


if __name__ == "__main__":
    app.run()
