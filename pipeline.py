"""Ingest, build and test a candidate schema, then publish it atomically."""
import subprocess
import sys
from pathlib import Path

from connection import connect

ROOT = Path(__file__).resolve().parent
DBT = ROOT / "taxi_dbt"


def main():
    subprocess.run([sys.executable, str(ROOT / "ingest.py"), *sys.argv[1:]], check=True)
    subprocess.run(
        ["dbt", "build", "--project-dir", str(DBT), "--profiles-dir", str(DBT)],
        check=True,
    )
    with connect("TAXI_BUILD") as connection, connection.cursor() as cursor:
        cursor.execute("select coalesce(sum(trip_count), 0) from mart_trips_daily")
        (trips,) = cursor.fetchone()
        if trips <= 0:
            raise RuntimeError("The candidate dashboard contains no eligible trips")
        cursor.execute("alter schema taxi_build swap with taxi_published")
        print(f"Published {trips:,} eligible trips to TAXI_PUBLISHED")


if __name__ == "__main__":
    main()
