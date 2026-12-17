-- Сверка дневной витрины ДЗ №6 с исходными поездками.
WITH expected AS (
    SELECT
        pickup_day,
        COUNT(*) AS trips,
        SUM(amount_cents) AS revenue_cents,
        ROUND(AVG(trip_distance), 3) AS avg_distance
    FROM team32.team32_taxi
    GROUP BY pickup_day
)
SELECT
    COALESCE(expected.pickup_day, daily.pickup_day) AS pickup_day,
    expected.trips AS source_trips,
    daily.trips AS mart_trips,
    expected.revenue_cents,
    daily.revenue * 100 AS mart_revenue_cents,
    expected.avg_distance AS source_avg_distance,
    daily.avg_distance AS mart_avg_distance
FROM expected
FULL JOIN team32.team32_daily AS daily
    ON COALESCE(CAST(expected.pickup_day AS VARCHAR), '') = COALESCE(CAST(daily.pickup_day AS VARCHAR), '')
WHERE expected.trips IS DISTINCT FROM daily.trips
   OR expected.revenue_cents IS DISTINCT FROM daily.revenue * 100
   OR expected.avg_distance IS DISTINCT FROM daily.avg_distance
ORDER BY pickup_day;

-- Проверка дублей в справочнике. Датасет сводит их к одной подписи на код.
SELECT location_id, COUNT(*) AS duplicates
FROM public.taxi_zones
WHERE location_id IS NOT NULL
GROUP BY location_id
HAVING COUNT(*) > 1
ORDER BY duplicates DESC, location_id;

-- Отрицательная сумма учитывается в выручке и выводится отдельно для проверки.
SELECT
    COUNT(*) AS trips,
    SUM(amount_cents) / 100.0 AS revenue_usd,
    ROUND(AVG(trip_distance), 3) AS avg_distance_miles,
    COUNT(*) FILTER (WHERE pickup_day IS NULL) AS missing_pickup_day,
    COUNT(*) FILTER (
        WHERE pickup_day < DATE '2024-01-01' OR pickup_day >= DATE '2024-02-01'
    ) AS outside_jan_2024,
    COUNT(*) FILTER (
        WHERE NOT EXISTS (
            SELECT 1 FROM public.taxi_zones AS zones WHERE zones.location_id = taxi.pickup_zone_id
        )
    ) AS unmatched_zone,
    COUNT(*) FILTER (WHERE amount_cents IS NULL) AS missing_amount,
    COUNT(*) FILTER (WHERE amount_cents < 0) AS negative_amount,
    COUNT(*) FILTER (WHERE trip_distance IS NULL OR trip_distance < 0) AS invalid_distance,
    COUNT(*) FILTER (
        WHERE pickup_at IS NULL OR dropoff_at IS NULL OR dropoff_at < pickup_at
    ) AS invalid_trip_time
FROM team32.team32_taxi AS taxi;
