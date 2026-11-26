# NYC yellow taxi demand and fares

Eric Wu · MLDS 430 Data Warehousing Final Project

This project examines where and when NYC yellow taxi pickups were concentrated in January–March 2025, how weekday and weekend hourly patterns compare, and how base fares vary with distance.

## Pipeline

```mermaid
flowchart LR
  A["TLC monthly Parquet + zone CSV"] --> C["Python + Snowflake internal stage"]
  B["NYC Open Data SODA API"] --> C
  C --> D["Snowflake · TAXI_RAW"]
  D --> E["dbt build + tests · TAXI_BUILD"]
  E --> F["Schema swap · TAXI_PUBLISHED"]
  F --> G["Streamlit"]
```

- [TLC Trip Record Data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) supplies the three monthly yellow taxi files and the taxi zone CSV.
- [NYC Open Data Pickups and Drop-offs by Taxi Zone and Industry](https://data.cityofnewyork.us/Transportation/Pickups-and-Drop-offs-by-Taxi-Zone-and-Industry/c5iv-bn4s) supplies monthly pickup counts by taxi zone through a direct Python request to the SODA API. This extract is loaded into Snowflake, modeled in dbt and displayed in Streamlit as a source comparison. The main trip metrics use the row-level Parquet data. The [Yellow Trips Data Dictionary](https://www.nyc.gov/assets/tlc/downloads/pdf/data_dictionary_trip_records_yellow.pdf) defines the fields and payment codes.
- Python downloads each file to a temporary directory. Snowflake scans the staged file and stores the original trip fields as a VARIANT with the file name, one-based source row number and load timestamp. The row insert and load-log insert share a transaction, and successful files are skipped on retry. The raw names for the zone and API extracts are their staged JSON filenames.
- dbt builds seven Snowflake tables. A successful build swaps the candidate and published schemas in one operation. A failed build leaves the last published snapshot available. Run one pipeline invocation at a time. The Airflow example enforces this for its own DAG runs.

## Run locally

Use Python 3.11 or 3.12 and an existing Snowflake database and warehouse. Set up a Snowflake project role with warehouse and database usage and permission to create the three project schemas. Run all setup statements with that same role so it owns both schemas involved in the swap. The examples assume standard unquoted Snowflake identifiers.

1. Create a virtual environment and configure key-pair authentication. Put a PKCS#8 private key outside this repository and use the corresponding public key registered to your Snowflake user.

   ```sh
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   cp .env.example .env
   # Edit .env with your own account, warehouse, role, and key path.
   source .env
   ```

2. In Snowsight, select the role, warehouse and database from your environment configuration and run [sql/setup.sql](sql/setup.sql). Use a small warehouse with auto-suspend and auto-resume if your account permits it.
3. Run a January smoke test, then build the full snapshot. The second run skips January's completed raw loads and republishes all three months.

   ```sh
   python pipeline.py --months 2025-01
   python pipeline.py
   streamlit run app.py
   ```

   To check the connection or parse the dbt project independently, run `dbt debug --project-dir taxi_dbt --profiles-dir taxi_dbt` or `dbt parse --project-dir taxi_dbt --profiles-dir taxi_dbt`. If SODA rate-limits the requests, set `SOCRATA_APP_TOKEN` to your own optional app token and retry.
4. Run [sql/verify.sql](sql/verify.sql) in the project database. Check the raw load log, compare modeled and eligible counts, and compare the mart count and weighted averages with the default dashboard KPIs. Inspect the API-vs-Parquet audit for differences. Count differences may reflect zone reporting coverage, publication revisions and trips whose pickup timestamps fall outside their source file month. The coverage test checks that corresponding source months exist. It does not require count equality across the two releases.

## Models

| Model | Grain and purpose |
| --- | --- |
| `stg_taxi_trips` | One row per source record. Types fields and flags eligibility. |
| `dim_zones` | One row per TLC location ID. |
| `fct_trips` | One row per source record. Joins pickup and drop-off zones and calculates duration, local pickup hour, ISO weekday and fare per mile. |
| `mart_zone_hourly` | One row per date, pickup hour, zone and payment type for heatmap and rankings. |
| `mart_trips_daily` | One row per date, pickup borough and payment type for trend and weighted metrics. |
| `mart_fare_sample` | Up to 30 deterministic sample rows per date, borough and payment type. |
| `mart_source_audit` | One row per pickup month with raw Parquet, API and eligible trip counts. |

Main charts exclude trips with missing location IDs, missing or reversed timestamps, pickup outside the file month, nonpositive distance, or missing or negative base fare. Rows with populated but unmatched location IDs remain visible as Unknown. The file name and row number form the trip key. Matching timestamps and fares alone do not identify a duplicate. The eligibility flags and original rows remain available for review.

The weekday heatmap shows mean pickups per occurrence of the weekday in the selected dates, so partial weeks do not overweight weekdays that occur more often. The top zones chart and daily trend show total pickups. The scatterplot is for exploration and uses a capped stratified sample. Borough and payment filters apply to the main charts and borough comparison. The source audit shows full calendar months overlapping the date filter. Base fare is TLC's `fare_amount` field, excluding separately reported tips and surcharges. Pickup counts describe eligible recorded taxi trips in this quarter. They cannot measure unmet demand or driver profit.

## Results

The full-quarter Snowflake run loaded **11,198,026 raw trips** and published **10,415,508 eligible trips**. All **seven dbt models** and **16 data tests** succeeded. The January-only run published 3,254,520 eligible trips. The subsequent full run skipped the completed January files and the zone lookup.

- **Where.** Midtown Center recorded the most eligible pickups (487,276). Upper East Side South (473,488) and Upper East Side North (437,217) followed, with JFK Airport (398,893) fourth.
- **When.** The busiest hour was 6 p.m. on both weekdays and weekends. At 8 a.m., weekdays averaged 5,604 pickups versus 2,132 on weekends. At midnight, weekends averaged 7,336 versus 1,883 on weekdays.
- **Fare.** Mean base fare was $18.52 overall. It rose from $11.84 on trips from 1 to under 2 miles to $27.95 on trips from 5 to under 6 miles. Even within the 5-to-under-6-mile band, the middle half of base fares ran from $24.70 to $30.30.

Streamlit rendered all four charts, matched the Snowflake KPIs and updated the results when filtered to Queens. Use [sql/verify.sql](sql/verify.sql) to reproduce the findings from the published tables.

## Optional Airflow

[dags/taxi_pipeline.py](dags/taxi_pipeline.py) provides an on-demand DAG for the fixed historical snapshot. With an existing Airflow installation, install the requirements in the worker environment, make this project and the key accessible to the worker, set `TAXI_PROJECT_DIR` to the worker-visible project path, and pass in the Snowflake environment variables. Put the DAG in Airflow's DAGs folder and trigger `nyc_yellow_taxi_q1_2025`. This DAG has no automatic schedule and does not ingest future months.

## Submission

After a successful warehouse run, use [DEMO.md](DEMO.md) to record a 2–3 minute walkthrough. Push the project files to GitHub, grant reviewer access to `adashofdata` and `Hibb-bb`, and submit the repository link and recording on Canvas. The project brief lists Monday, December 7, 2026 at 11:59 p.m. as the deadline.
