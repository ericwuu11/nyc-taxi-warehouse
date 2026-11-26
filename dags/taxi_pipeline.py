"""Run the fixed Q1 snapshot on demand for the optional Airflow demo."""
import os
import shlex
import sys
from datetime import timedelta
from pathlib import Path

import pendulum

try:
    from airflow.sdk import DAG
    from airflow.providers.standard.operators.bash import BashOperator
except ImportError:
    from airflow import DAG
    from airflow.operators.bash import BashOperator

root = Path(os.getenv("TAXI_PROJECT_DIR", str(Path(__file__).resolve().parents[1])))
command = f"{shlex.quote(sys.executable)} {shlex.quote(str(root / 'pipeline.py'))}"

with DAG(
    dag_id="nyc_yellow_taxi_q1_2025",
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=5)},
    tags=["snowflake", "dbt", "nyc-tlc"],
) as dag:
    BashOperator(
        task_id="ingest_build_test_publish",
        bash_command=command,
        execution_timeout=timedelta(hours=3),
    )
