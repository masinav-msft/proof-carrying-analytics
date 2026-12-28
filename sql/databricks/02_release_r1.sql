-- Release R1: 100 late cancellations arrive after the R0 cutoff. Applied as a MERGE so R0 stays replayable by Delta version.
MERGE INTO {RAW}.fact_subscriptions t USING (SELECT subscription_id, end_ts FROM read_files('{VOL}/fact_subscriptions.parquet')) s
  ON t.subscription_id = s.subscription_id WHEN MATCHED AND t.end_ts IS DISTINCT FROM s.end_ts THEN UPDATE SET end_ts = s.end_ts;
INSERT INTO {RAW}.fact_churn SELECT churn_event_id, customer_id, event_ts, ingest_ts, region_at_event, reason_code FROM read_files('{VOL}/fact_churn.parquet') WHERE ingest_ts >= TIMESTAMP '2026-10-02T06:00:00Z';
