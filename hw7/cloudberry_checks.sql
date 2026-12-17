SELECT current_user, current_database();

SELECT gp_segment_id AS segment, COUNT(*) AS trips
FROM team32.team32_taxi
GROUP BY gp_segment_id
ORDER BY gp_segment_id;

SELECT
    sotdtablename AS table_name,
    sotdsize + sotdtoastsize + sotdadditionalsize AS bytes
FROM gp_toolkit.gp_size_of_table_disk
WHERE sotdschemaname = 'team32'
  AND sotdtablename IN ('team32_taxi', 'team32_daily')
ORDER BY sotdtablename;

SELECT pickup_day, trips, revenue, avg_distance
FROM team32.team32_daily
ORDER BY pickup_day;
