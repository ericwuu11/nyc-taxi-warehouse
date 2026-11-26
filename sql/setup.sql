-- Select your project database and warehouse before running this script.
create schema if not exists taxi_raw;
create schema if not exists taxi_build;
create schema if not exists taxi_published;

create stage if not exists taxi_raw.tlc_stage;
create file format if not exists taxi_raw.parquet_format
  type = parquet use_logical_type = true use_vectorized_scanner = true;
create file format if not exists taxi_raw.json_format type = json;

create table if not exists taxi_raw.file_log (
  source_file varchar not null,
  row_count number not null,
  loaded_at timestamp_ltz not null default current_timestamp()
);

create table if not exists taxi_raw.ingest_lock as select 0::number as revision;

create table if not exists taxi_raw.trips (
  payload variant not null,
  source_file varchar not null,
  source_row number not null,
  loaded_at timestamp_ltz not null default current_timestamp()
);

create table if not exists taxi_raw.zones like taxi_raw.trips;
create table if not exists taxi_raw.api_pickups like taxi_raw.trips;
