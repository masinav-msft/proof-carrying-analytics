"""Deploy the Databricks side: python deploy/deploy_databricks.py [setup|r0|r1]"""
import sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src"))
from pca.platforms import CFG, DBX, dbsql, dbx, save_cfg, _req

CAT, RAW, GOV = CFG["catalog"], CFG["raw_schema"], CFG["gov_schema"]
VOL = f"/Volumes/{CAT}/{RAW}/landing"


def run(file, rel):
    sql = "\n".join(l for l in (ROOT / "sql/databricks" / file).read_text(encoding="utf-8-sig").splitlines() if not l.startswith("--"))
    for k, v in {"{CATGOV}": f"{CAT}.{GOV}", "{RAW}": RAW, "{GOV}": GOV, "{VOL}": VOL, "{REL}": rel}.items():
        sql = sql.replace(k, v)
    for st in filter(str.strip, sql.split(";\n")):
        r = dbsql(st.rstrip().rstrip(";")); print(f"  {r['ms']:>6} ms  {st.strip().splitlines()[0][:100]}")


def setup():
    if not CFG.get("warehouse_id"):
        w = dbx("POST", "/api/2.0/sql/warehouses", json={"name": "pca-lab-wh", "cluster_size": "2X-Small", "max_num_clusters": 2, "min_num_clusters": 1,
                "auto_stop_mins": 10, "enable_serverless_compute": True, "warehouse_type": "PRO"})
        save_cfg(warehouse_id=w["id"])
    for s in (RAW, GOV):
        dbsql(f"CREATE SCHEMA IF NOT EXISTS {s} COMMENT 'Proof-Carrying Analytics POC (synthetic data)'", schema="default")
        for pr in ("USE SCHEMA", "SELECT", "EXTERNAL USE SCHEMA"):
            dbsql(f"GRANT {pr} ON SCHEMA {s} TO `{CFG['mirror_principal']}`", schema="default")
    dbsql(f"DROP TABLE IF EXISTS {RAW}.t0")
    dbsql(f"CREATE VOLUME IF NOT EXISTS {RAW}.landing")
    for f in sorted((ROOT / "data/out").glob("*.parquet")):
        _req("PUT", f"{CFG['databricks_host']}/api/2.0/fs/files{VOL}/{f.name}?overwrite=true", DBX, data=f.read_bytes()); print("  uploaded", f.name)
    dbsql(f"""CREATE TABLE IF NOT EXISTS {GOV}.release_manifest (release_id STRING, ingest_cutoff_utc TIMESTAMP, subscriptions_version BIGINT,
              churn_version BIGINT, snapshot_version BIGINT, metric_id STRING, metric_version STRING, published_at TIMESTAMP, is_current BOOLEAN)""")


def publish(rel, cutoff):
    v = {t: dbsql(f"DESCRIBE HISTORY {t} LIMIT 1")["rows"][0]["version"] for t in (f"{RAW}.fact_subscriptions", f"{RAW}.fact_churn", f"{GOV}.customer_quarter_snapshot")}
    a, b, c = v.values()
    dbsql(f"UPDATE {GOV}.release_manifest SET is_current = false WHERE is_current")
    dbsql(f"INSERT INTO {GOV}.release_manifest VALUES ('{rel}', TIMESTAMP '{cutoff}', {a}, {b}, {c}, 'CUSTOMER_CHURN_RATE', '1.0', current_timestamp(), true)")
    print(rel, v)


if __name__ == "__main__":
    step = sys.argv[1]
    if step == "setup": setup()
    if step == "r0": run("01_raw_tables.sql", "2026-Q3-R0"); run("03_governed_metric.sql", "2026-Q3-R0"); publish("2026-Q3-R0", "2026-10-02T06:00:00Z")
    if step == "signals": run("04_signal_evidence.sql", "")
    if step == "r1": run("02_release_r1.sql", "2026-Q3-R1"); run("03_governed_metric.sql", "2026-Q3-R1"); publish("2026-Q3-R1", "2026-10-08T06:00:00Z")
    if step in ("r0", "r1"):
        for r in dbsql(f"SELECT quarter_id, MEASURE(eligible_customers) e, MEASURE(churned_customers) c, MEASURE(churn_rate) r, max(release_id) rel FROM {GOV}.churn_metrics WHERE region='West' AND quarter_id>='2026-Q2' GROUP BY quarter_id ORDER BY 1")["rows"]: print(r)


