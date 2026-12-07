\pset pager off
BEGIN;

DROP EXTERNAL TABLE IF EXISTS team32.team32_ext;
DROP TABLE IF EXISTS team32.team32_daily;
DROP TABLE IF EXISTS team32.team32_taxi;

CREATE EXTERNAL TABLE team32.team32_ext (
    pickup_day DATE,
    pickup_zone_id INTEGER,
    passenger_count NUMERIC(8,2),
    trip_distance NUMERIC(12,3),
    amount_cents BIGINT,
    vendor_id INTEGER,
    pickup_at TIMESTAMP,
    dropoff_at TIMESTAMP
)
LOCATION ('gpfdist://team-05-en:8081/team32/taxi_small.csv')
FORMAT 'CSV' (HEADER);

SELECT count(*) AS external_rows FROM team32.team32_ext;
SELECT count(*) = :source_rows AS external_ok FROM team32.team32_ext \gset
\if :external_ok
\else
    DO $$ BEGIN RAISE EXCEPTION 'Число строк внешней таблицы не совпало с CSV'; END $$;
\endif

CREATE TABLE team32.team32_taxi (
    LIKE team32.team32_ext
)
DISTRIBUTED BY (pickup_at);

INSERT INTO team32.team32_taxi SELECT * FROM team32.team32_ext;
SELECT count(*) AS internal_rows FROM team32.team32_taxi;
SELECT count(*) = :source_rows AS internal_ok FROM team32.team32_taxi \gset
\if :internal_ok
\else
    DO $$ BEGIN RAISE EXCEPTION 'Число строк внутренней таблицы не совпало с CSV'; END $$;
\endif

SELECT gp_segment_id, count(*) AS rows
FROM team32.team32_taxi
GROUP BY gp_segment_id ORDER BY gp_segment_id;

SELECT count(*) = 2 AND min(segment) = 0 AND max(segment) = 1
       AND max(rows) <= 2 * min(rows) AS distribution_ok
FROM (
    SELECT gp_segment_id AS segment, count(*) AS rows
    FROM team32.team32_taxi GROUP BY gp_segment_id
) AS distribution \gset
\if :distribution_ok
\else
    DO $$ BEGIN RAISE EXCEPTION 'Распределение не соответствует условию'; END $$;
\endif

SELECT vendor_id, count(*) AS trips,
       (sum(amount_cents) / 100.0)::NUMERIC(18,2) AS revenue,
       round(avg(trip_distance), 3) AS avg_distance
FROM team32.team32_taxi
GROUP BY vendor_id ORDER BY revenue DESC;

SELECT zones.borough, zones.zone, count(*) AS trips,
       (sum(taxi.amount_cents) / 100.0)::NUMERIC(18,2) AS revenue
FROM team32.team32_taxi AS taxi
JOIN public.taxi_zones AS zones ON taxi.pickup_zone_id = zones.location_id
GROUP BY zones.borough, zones.zone
ORDER BY revenue DESC, zones.borough, zones.zone LIMIT 10;

CREATE TABLE team32.team32_daily AS
SELECT pickup_day, count(*) AS trips,
       (sum(amount_cents) / 100.0)::NUMERIC(18,2) AS revenue,
       round(avg(trip_distance), 3) AS avg_distance
FROM team32.team32_taxi
GROUP BY pickup_day
DISTRIBUTED BY (pickup_day);

SELECT * FROM team32.team32_daily ORDER BY pickup_day;
SELECT sum(trips) = :source_rows AS daily_ok FROM team32.team32_daily \gset
\if :daily_ok
\else
    DO $$ BEGIN RAISE EXCEPTION 'Число поездок в витрине не совпало с CSV'; END $$;
\endif

ANALYZE team32.team32_taxi;
ANALYZE team32.team32_daily;

SELECT sotdtablename AS table_name,
       sotdsize + sotdtoastsize + sotdadditionalsize AS bytes
FROM gp_toolkit.gp_size_of_table_disk
WHERE sotdschemaname = 'team32'
  AND sotdtablename IN ('team32_taxi', 'team32_daily')
ORDER BY sotdtablename;

DROP EXTERNAL TABLE team32.team32_ext;
SELECT to_regclass('team32.team32_ext') IS NULL AS external_removed;
COMMIT;
