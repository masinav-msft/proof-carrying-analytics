"""Observe how long each Fabric surface keeps serving the previous release after Databricks publishes."""
import sys, time, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src"))
from pca.platforms import CFG, dax, tsql, dbsql
Q = (ROOT / "sql/fabric/churn_independent.sql").read_text(encoding="utf-8-sig").replace("{RAW}", CFG["raw_schema"]).replace("{GOV}", CFG["gov_schema"])
D = """EVALUATE CALCULATETABLE(ROW("eligible",[Eligible Customers],"churned",[Churned Customers],"release_id",[Release In Use]),Region[Region]="West",'Calendar Quarter'[Quarter]="2026-Q3")"""
log, t0 = [], time.time()
for _ in range(int(sys.argv[1])):
    d = dbsql(f"SELECT MEASURE(eligible_customers) eligible, MEASURE(churned_customers) churned, MAX(release_id) release_id FROM {CFG['gov_schema']}.churn_metrics WHERE region='West' AND quarter_id='2026-Q3'")["rows"][0]
    x = dax(D, CFG["model_governed"])["rows"][0]
    s = tsql("SET NOCOUNT ON;" + Q, CFG["sql_endpoint_server"], "pca_uc_mirror", ("West", "2026-Q3"))["rows"][0]
    r = {"seconds_after_start": round(time.time() - t0), "databricks": [int(d["churned"]), d["release_id"]], "direct_lake": [x["churned"], x["release_id"]], "fabric_sql": [s["churned"], s["release_id"]]}
    log.append(r); print(r); time.sleep(20)
(ROOT / "results/staleness_observation.json").write_text(json.dumps(log, indent=1))
