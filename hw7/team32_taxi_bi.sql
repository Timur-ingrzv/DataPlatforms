WITH zones AS (
    SELECT
        location_id,
        MIN(COALESCE(borough || ' / ', '') || zone) AS pickup_area
    FROM public.taxi_zones
    WHERE location_id IS NOT NULL
    GROUP BY location_id
)
SELECT
    taxi.pickup_day,
    CAST(taxi.pickup_day AS VARCHAR) AS pickup_date,
    taxi.vendor_id,
    taxi.pickup_zone_id,
    CASE
        WHEN zones.pickup_area IS NOT NULL THEN zones.pickup_area
        WHEN taxi.pickup_zone_id IS NOT NULL THEN 'Код ' || CAST(taxi.pickup_zone_id AS VARCHAR)
        ELSE 'Зона не указана'
    END AS pickup_area,
    taxi.amount_cents,
    taxi.trip_distance,
    CASE WHEN taxi.pickup_day IS NULL THEN 1 ELSE 0 END AS missing_pickup_day,
    CASE
        WHEN taxi.pickup_day < DATE '2024-01-01' OR taxi.pickup_day >= DATE '2024-02-01'
        THEN 1 ELSE 0
    END AS outside_jan_2024,
    CASE WHEN zones.location_id IS NULL THEN 1 ELSE 0 END AS unmatched_zone,
    CASE WHEN taxi.amount_cents IS NULL THEN 1 ELSE 0 END AS missing_amount,
    CASE WHEN taxi.amount_cents < 0 THEN 1 ELSE 0 END AS negative_amount,
    CASE WHEN taxi.trip_distance IS NULL OR taxi.trip_distance < 0 THEN 1 ELSE 0 END AS invalid_distance,
    CASE
        WHEN taxi.pickup_at IS NULL OR taxi.dropoff_at IS NULL OR taxi.dropoff_at < taxi.pickup_at
        THEN 1 ELSE 0
    END AS invalid_trip_time
FROM team32.team32_taxi AS taxi
LEFT JOIN zones
    ON zones.location_id = taxi.pickup_zone_id
