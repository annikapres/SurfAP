import marimo

__generated_with = "0.25.1"
app = marimo.App(width="medium", app_title="Swell Scout")


@app.cell
def _():
    import marimo as mo
    import duckdb
    import altair as alt
    import polars as pl

    return alt, duckdb, mo, pl


@app.cell
def _(mo):
    mo.md("""
    # 🌊 Swell Scout
    Find New England surf spots that match **your** skill level and the board you should bring.
    """)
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
def _(mo, skill_levels, states):
    skill_dropdown = mo.ui.dropdown(
        options=list(skill_levels.keys()),
        value="Beginner",
        label="Your skill level",
    )
    state_multiselect = mo.ui.multiselect(
        options=states,
        value=states,
        label="States to search",
    )
    mo.hstack([skill_dropdown, state_multiselect])
    return skill_dropdown, state_multiselect


@app.cell
def _(mo, skill_dropdown, skill_levels):
    chosen = skill_levels[skill_dropdown.value]
    mo.md(
        f"""
        **{skill_dropdown.value}** wave range: {chosen["min_face_ft"]}–{chosen["max_face_ft"]} ft face height.

        Suggested board: **{chosen["suggested_board"]}** — {chosen["board_reason"]}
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
        label="Matching surf spots (click a row for its 7-day trend)",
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
def _(alt, mo, pl, table_rows):
    if len(table_rows) == 0:
        mo.output.replace(mo.md("*No spots match — try widening your states or skill level.*"))
    else:
        bar = (
            alt.Chart(pl.DataFrame(table_rows))
            .mark_bar(color="#F2CA95")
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
def _(alt, con, mo, pl, spots_table):
    if len(spots_table.value) == 0:
        mo.output.replace(mo.md("*Click a row above to see its 7-day wave height trend.*"))
    else:
        selected_spot_id = spots_table.value[0]["spot_id"]
        selected_name = spots_table.value[0]["name"]

        trend_rows = con.execute(
            "SELECT time, wave_height_ft FROM surf_forecasts WHERE spot_id = ? ORDER BY time",
            [selected_spot_id],
        ).fetchall()

        trend_data = []
        for _row in trend_rows:
            trend_data.append({"time": _row[0], "wave_height_ft": _row[1]})

        trend_chart = (
            alt.Chart(pl.DataFrame(trend_data))
            .mark_line(color="#AEC4BE", point=True)
            .encode(
                x="time:T",
                y=alt.Y("wave_height_ft:Q", title="Wave height (ft)"),
                tooltip=["time:T", "wave_height_ft:Q"],
            )
            .properties(title=f"7-day wave height forecast — {selected_name}")
        )
        mo.output.replace(mo.ui.altair_chart(trend_chart))
    return


if __name__ == "__main__":
    app.run()
