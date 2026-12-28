-- CUSTOMER_CHURN_RATE v1.0, materialised at customer grain so that every engine shares one eligible population.
CREATE OR REPLACE TABLE {GOV}.customer_quarter_snapshot
COMMENT 'Governed cohort for CUSTOMER_CHURN_RATE v1.0. One row per customer active at the start of a UTC calendar quarter.'
TBLPROPERTIES ('pca.metric_id'='CUSTOMER_CHURN_RATE','pca.metric_version'='1.0','pca.release_id'='{REL}') AS
WITH eligible AS (
  SELECT q.quarter_id, q.quarter_start_utc, q.next_quarter_start_utc, s.customer_id, MAX(s.plan_name) AS plan_at_start
  FROM {RAW}.dim_quarter q JOIN {RAW}.fact_subscriptions s
    ON s.start_ts < q.quarter_start_utc AND (s.end_ts IS NULL OR s.end_ts >= q.quarter_start_utc)
  GROUP BY ALL),
total_loss AS (            -- instants after which the customer holds no subscription
  SELECT e.customer_id, e.end_ts AS loss_ts FROM {RAW}.fact_subscriptions e
  WHERE e.end_ts IS NOT NULL AND NOT EXISTS (
    SELECT 1 FROM {RAW}.fact_subscriptions s WHERE s.customer_id = e.customer_id
      AND s.start_ts <= e.end_ts AND (s.end_ts IS NULL OR s.end_ts > e.end_ts))),
first_loss AS (
  SELECT e.quarter_id, e.customer_id, MIN(l.loss_ts) AS churn_ts FROM eligible e JOIN total_loss l
    ON l.customer_id = e.customer_id AND l.loss_ts >= e.quarter_start_utc AND l.loss_ts < e.next_quarter_start_utc
  GROUP BY ALL)
SELECT e.quarter_id, r.region_name AS region_at_start, e.plan_at_start, e.customer_id,
       CASE WHEN f.churn_ts IS NULL THEN 0 ELSE 1 END AS is_churned, f.churn_ts, '{REL}' AS release_id
FROM eligible e
JOIN {RAW}.customer_region_history r ON r.customer_id = e.customer_id
  AND r.valid_from < e.quarter_start_utc AND (r.valid_to IS NULL OR r.valid_to >= e.quarter_start_utc)
LEFT JOIN first_loss f ON f.customer_id = e.customer_id AND f.quarter_id = e.quarter_id;
CREATE OR REPLACE TABLE {GOV}.dim_region COMMENT 'Approved region keys.' AS SELECT DISTINCT region_name FROM {RAW}.dim_region_alias;
CREATE OR REPLACE TABLE {GOV}.dim_plan COMMENT 'Approved plan keys.' AS SELECT DISTINCT plan_name FROM {RAW}.fact_subscriptions;
CREATE OR REPLACE VIEW {GOV}.churn_metrics
WITH METRICS LANGUAGE YAML AS $$
version: 1.1
comment: "Governed customer churn. CUSTOMER_CHURN_RATE v1.0. Always use these measures for churn."
source: {CATGOV}.customer_quarter_snapshot
dimensions:
  - name: quarter_id
    expr: quarter_id
    comment: "UTC calendar quarter, for example 2026-Q3"
    display_name: "Calendar quarter"
  - name: region
    expr: region_at_start
    comment: "Customer region at quarter start: West, East, Central, South"
    display_name: "Region"
    synonyms: ["Western region", "market", "area"]
  - name: plan_name
    expr: plan_at_start
    comment: "Plan held at quarter start"
    display_name: "Plan"
  - name: release_id
    expr: release_id
    comment: "Approved data release"
    display_name: "Release"
measures:
  - name: eligible_customers
    expr: COUNT(DISTINCT customer_id)
    comment: "Customers active at quarter start"
    display_name: "Eligible customers"
  - name: churned_customers
    expr: COUNT(DISTINCT customer_id) FILTER (WHERE is_churned = 1)
    comment: "Eligible customers who lost all subscriptions during the quarter, counted once"
    display_name: "Churned customers"
  - name: churn_rate
    expr: COUNT(DISTINCT customer_id) FILTER (WHERE is_churned = 1) / NULLIF(COUNT(DISTINCT customer_id), 0)
    comment: "CUSTOMER_CHURN_RATE v1.0 as a fraction. Multiply by 100 for percent."
    display_name: "Customer churn rate"
    synonyms: ["churn", "attrition rate", "customer churn"]
$$;
