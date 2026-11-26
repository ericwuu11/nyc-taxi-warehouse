"""Load original TLC Parquet rows, the zone lookup, and SODA zone-level pickup counts."""
import argparse
import csv
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from connection import connect

TLC = "https://d37ci6vzurychx.cloudfront.net"
ZONES = f"{TLC}/misc/taxi_zone_lookup.csv"
API = "https://data.cityofnewyork.us/resource/c5iv-bn4s.json"
MONTHS = ("2025-01", "2025-02", "2025-03")


def http_session():
    session = requests.Session()
    retry = Retry(
        total=4, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504)
    )
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def download(session, url, path):
    with session.get(url, stream=True, timeout=(15, 120)) as response:
        response.raise_for_status()
        with path.open("wb") as output:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                output.write(chunk)


def pickup_counts(session, month):
    token = os.getenv("SOCRATA_APP_TOKEN")
    response = session.get(
        API,
        params={
            "$where": (
                f"metric_month = '{month}-01' AND industry = 'Yellow Taxi' "
                "AND pickup_dropoff = 'Pick-up'"
            ),
            "$order": "locationid",
            "$limit": 1000,
        },
        headers={"X-App-Token": token} if token else {},
        timeout=(15, 120),
    )
    response.raise_for_status()
    rows = response.json()
    locations = {int(row["locationid"]) for row in rows}
    if not rows or len(rows) >= 1000 or len(locations) != len(rows):
        raise ValueError(f"API returned incomplete or duplicate zone counts for {month}")
    if any(int(row["trip_count"]) < 0 for row in rows):
        raise ValueError(f"API returned a negative pickup count for {month}")
    return rows


def write_json_rows(path, rows):
    with path.open("w", encoding="utf-8") as output:
        for row in rows:
            output.write(json.dumps(row) + "\n")


def already_loaded(cursor, name):
    return cursor.execute(
        "select 1 from taxi_raw.file_log where source_file = %s limit 1", (name,)
    ).fetchone() is not None


def load_file(cursor, name, table, prepare):
    if already_loaded(cursor, name):
        print(f"Skipping {name}")
        return

    stage = f"@taxi_raw.tlc_stage/{uuid4().hex}"
    with TemporaryDirectory(prefix="taxi_") as directory:
        path = Path(directory) / name
        prepare(path)
        file_format = "parquet_format" if path.suffix == ".parquet" else "json_format"
        upload_uri = f"file://{path}".replace("'", "''")
        cursor.execute(f"put '{upload_uri}' {stage} auto_compress=false")
        try:
            cursor.execute("begin")
            # A single pre-existing row serializes the log check and commit.
            cursor.execute("update taxi_raw.ingest_lock set revision = revision + 1")
            if already_loaded(cursor, name):
                cursor.execute("rollback")
                return
            cursor.execute(
                f"""
                insert into taxi_raw.{table} (payload, source_file, source_row)
                select s.$1, %s, metadata$file_row_number
                from {stage} (file_format => 'TAXI_RAW.{file_format.upper()}') s
                """,
                (name,),
            )
            count = cursor.rowcount
            if count <= 0:
                raise RuntimeError(f"No rows loaded for {name}")
            cursor.execute(
                "insert into taxi_raw.file_log (source_file, row_count) values (%s, %s)",
                (name, count),
            )
            cursor.execute("commit")
            print(f"Loaded {count:,} rows from {name}")
        except Exception:
            cursor.execute("rollback")
            raise
        finally:
            cursor.execute(f"remove {stage}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--months", nargs="+", choices=MONTHS, default=list(MONTHS))
    args = parser.parse_args()

    with http_session() as session, connect("TAXI_RAW") as connection, connection.cursor() as cursor:
        def prepare_zones(path):
            csv_path = path.with_suffix(".csv")
            download(session, ZONES, csv_path)
            with csv_path.open(encoding="utf-8-sig", newline="") as source:
                write_json_rows(path, csv.DictReader(source))

        load_file(cursor, "taxi_zone_lookup.json", "zones", prepare_zones)
        for month in args.months:
            filename = f"yellow_tripdata_{month}.parquet"
            load_file(
                cursor, filename, "trips",
                lambda path: download(session, f"{TLC}/trip-data/{filename}", path),
            )
            load_file(
                cursor, f"soda_pickups_{month}.json", "api_pickups",
                lambda path: write_json_rows(path, pickup_counts(session, month)),
            )


if __name__ == "__main__":
    main()
