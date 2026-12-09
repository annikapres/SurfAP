"""Builds db/database.duckdb from the CSV files in db/data/.
Run after db/make_data.py has produced surf_forecasts.csv.
"""

from pathlib import Path

import duckdb

DATA_DIR = Path(__file__).parent / "data"
DB_FILE = Path(__file__).parent / "database.duckdb"


def main() -> None:
    DB_FILE.unlink(missing_ok=True)  # rebuild from scratch each time
    con = duckdb.connect(str(DB_FILE))

    con.execute(f"""
        CREATE TABLE surf_spots AS
        SELECT * FROM read_csv_auto('{DATA_DIR / "surf_spots.csv"}')
    """)

    con.execute(f"""
        CREATE TABLE skill_levels AS
        SELECT * FROM read_csv_auto('{DATA_DIR / "skill_levels.csv"}')
    """)

    con.execute(f"""
        CREATE TABLE surf_forecasts AS
        SELECT * FROM read_csv_auto('{DATA_DIR / "surf_forecasts.csv"}')
    """)

    con.execute(f"""
        CREATE TABLE wetsuit_guide AS
        SELECT * FROM read_csv_auto('{DATA_DIR / "wetsuit_guide.csv"}')
    """)

    con.execute(f"""
        CREATE TABLE weather_forecasts AS
        SELECT * FROM read_csv_auto('{DATA_DIR / "weather_forecasts.csv"}')
    """)

    for table in ("surf_spots", "skill_levels", "surf_forecasts", "wetsuit_guide", "weather_forecasts"):
        count = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        print(f"{table}: {count} rows")

    con.close()
    print(f"Built {DB_FILE}")


if __name__ == "__main__":
    main()
