-- Fabric SQL analytics endpoint. Second implementation of CUSTOMER_CHURN_RATE v1.0.
-- Written with gaps-and-islands over raw subscriptions; it does not read the governed snapshot.
DECLARE @region varchar(20) = ?, @quarter varchar(10) = ?;
DECLARE @qs datetime2(6), @qe datetime2(6);
SELECT @qs = quarter_start_utc, @qe = next_quarter_start_utc FROM {RAW}.dim_quarter WHERE quarter_id = @quarter;
WITH ordered AS (
  SELECT customer_id, subscription_id, start_ts, ISNULL(end_ts, '9999-12-31') AS end_ts,
         MAX(ISNULL(end_ts, '9999-12-31')) OVER (PARTITION BY customer_id ORDER BY start_ts, subscription_id
                                               ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS covered_to
  FROM {RAW}.fact_subscriptions),
islands AS (
  SELECT customer_id, start_ts, end_ts,
         SUM(CASE WHEN covered_to >= start_ts THEN 0 ELSE 1 END) OVER (PARTITION BY customer_id ORDER BY start_ts, subscription_id ROWS UNBOUNDED PRECEDING) AS island
  FROM ordered),
coverage AS (SELECT customer_id, island, MIN(start_ts) AS on_ts, MAX(end_ts) AS off_ts FROM islands GROUP BY customer_id, island),
cohort AS (
  SELECT c.customer_id, CASE WHEN c.off_ts < @qe THEN 1 ELSE 0 END AS is_churned
  FROM coverage c JOIN {RAW}.customer_region_history r ON r.customer_id = c.customer_id
   AND r.valid_from < @qs AND (r.valid_to IS NULL OR r.valid_to >= @qs) AND r.region_name = @region
  WHERE c.on_ts < @qs AND c.off_ts >= @qs)
SELECT COUNT(DISTINCT customer_id) AS eligible, COUNT(DISTINCT CASE WHEN is_churned = 1 THEN customer_id END) AS churned,
  LOWER(CONVERT(varchar(64), HASHBYTES('SHA2_256', (SELECT STRING_AGG(CAST(customer_id AS varchar(max)), ',') WITHIN GROUP (ORDER BY customer_id) FROM cohort WHERE is_churned = 1)), 2)) AS churned_digest,
  LOWER(CONVERT(varchar(64), HASHBYTES('SHA2_256', (SELECT STRING_AGG(CAST(customer_id AS varchar(max)), ',') WITHIN GROUP (ORDER BY customer_id) FROM cohort)), 2)) AS eligible_digest,
  (SELECT MAX(release_id) FROM {GOV}.release_manifest WHERE is_current = 1) AS release_id
FROM cohort;

