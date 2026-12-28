-- Evidence for "why". Rates use customer-days at risk, not customer counts. A simple exposed / unexposed split
-- suffers immortal-time bias: customers who churn early have less time to be exposed, so any signal looks protective.
CREATE OR REPLACE TABLE {GOV}.churn_signal_evidence
COMMENT 'Associations between operational signals and churn, by region and quarter, as churners per 1,000 customer-days at risk. Association is not causation. Network incidents have no customer-level exposure, so those rates are null.' AS
WITH ev AS (
  SELECT 'PROMOTION_EXPIRY' AS signal, customer_id, expiry_ts AS ts FROM {RAW}.fact_promotion_expirations
  UNION ALL SELECT 'COMPLAINT', customer_id, complaint_ts FROM {RAW}.fact_customer_complaints),
x AS (
  SELECT c.quarter_id, c.region_at_start AS region_name, s.signal, c.customer_id, c.is_churned, q.quarter_start_utc AS qs,
         COALESCE(c.churn_ts, q.next_quarter_start_utc) AS exit_ts, COUNT(ev.ts) AS n_all, MIN(ev.ts) AS first_ts
  FROM {GOV}.customer_quarter_snapshot c JOIN {RAW}.dim_quarter q USING (quarter_id)
  CROSS JOIN (SELECT DISTINCT signal FROM ev) s
  LEFT JOIN ev ON ev.customer_id = c.customer_id AND ev.signal = s.signal AND ev.ts >= q.quarter_start_utc AND ev.ts < q.next_quarter_start_utc
  GROUP BY ALL),
d AS (
  SELECT *, first_ts IS NOT NULL AND first_ts < exit_ts AS exposed,
         (unix_timestamp(exit_ts) - unix_timestamp(qs)) / 86400D AS at_risk_days,
         CASE WHEN first_ts < exit_ts THEN (unix_timestamp(exit_ts) - unix_timestamp(first_ts)) / 86400D ELSE 0D END AS exposed_days FROM x)
SELECT quarter_id, region_name, signal, SUM(n_all) AS event_count, COUNT_IF(exposed) AS exposed_customers,
       COUNT_IF(exposed AND is_churned = 1) AS exposed_churned, COUNT_IF(NOT exposed AND is_churned = 1) AS unexposed_churned,
       ROUND(1000 * COUNT_IF(exposed AND is_churned = 1) / SUM(exposed_days), 4) AS exposed_rate_per_1000_days,
       ROUND(1000 * COUNT_IF(NOT exposed AND is_churned = 1) / SUM(at_risk_days - exposed_days), 4) AS unexposed_rate_per_1000_days
FROM d GROUP BY ALL
UNION ALL
SELECT q.quarter_id, i.region_name, 'NETWORK_INCIDENT', COUNT(*), NULL, NULL, NULL, NULL, NULL
FROM {RAW}.fact_network_incidents i JOIN {RAW}.dim_quarter q ON i.start_ts >= q.quarter_start_utc AND i.start_ts < q.next_quarter_start_utc GROUP BY ALL;
