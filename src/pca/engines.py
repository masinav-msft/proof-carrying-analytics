"""Deterministic execution layer: one bounded, parameterised, read-only query per engine."""
import json, re
from functools import lru_cache
from .models import ROOT, Contract, Observation, sha
from .platforms import CFG, PlatformError, dax, dbsql, tsql

C = Contract()
RAW, GOV = CFG.get("raw_schema", "pca_lab"), CFG.get("gov_schema", "pca_gov")
SQL_DBX = f"""SELECT MEASURE(eligible_customers) AS eligible, MEASURE(churned_customers) AS churned, MEASURE(churn_rate) AS rate, MAX(release_id) AS release_id,
 (SELECT sha2(array_join(array_sort(collect_list(customer_id)), ','), 256) FROM {GOV}.customer_quarter_snapshot WHERE region_at_start = :region AND quarter_id = :quarter AND is_churned = 1) AS churned_digest,
 (SELECT sha2(array_join(array_sort(collect_list(customer_id)), ','), 256) FROM {GOV}.customer_quarter_snapshot WHERE region_at_start = :region AND quarter_id = :quarter) AS eligible_digest
FROM {GOV}.churn_metrics WHERE region = :region AND quarter_id = :quarter"""
DAX = """EVALUATE CALCULATETABLE(ROW("eligible",[Eligible Customers],"churned",[Churned Customers],"rate",[Customer Churn Rate],"release_id",[Release In Use]),
 TREATAS({{"{region}"}},Region[Region]), TREATAS({{"{quarter}"}},'Calendar Quarter'[Quarter]))"""
TSQL = "SET NOCOUNT ON;\n" + (ROOT / "sql/fabric/churn_independent.sql").read_text(encoding="utf-8-sig").replace("{RAW}", RAW).replace("{GOV}", GOV)


def _obs(engine, q, quarter, fn, lineage=None):
    try:
        r = fn(); x = r["rows"][0]
        e, n = int(x["eligible"] or 0), int(x["churned"] or 0)
        rate = float(x["rate"]) if x.get("rate") is not None else (n / e if e else None)
        return Observation(engine=engine, lineage=lineage or C.lineage(engine), eligible=e, churned=n, rate=rate, release_id=x.get("release_id"), quarter=quarter,
                           churned_digest=x.get("churned_digest"), eligible_digest=x.get("eligible_digest"), query_hash=sha(q),
                           execution_ref=str(r.get("statement_id") or r.get("request_id") or "") or None, ms=r["ms"])
    except PlatformError as ex:
        return Observation(engine=engine, lineage=lineage or C.lineage(engine), quarter=quarter, query_hash=sha(q), error=re.sub(r"https?://\S+", "<url>", str(ex))[:160])
    except Exception as ex:      # driver, network or sign-in failure: report the type only, and let the verifier withhold
        return Observation(engine=engine, lineage=lineage or C.lineage(engine), quarter=quarter, query_hash=sha(q), error=f"execution failed ({type(ex).__name__})")


def databricks(region, quarter, tok=None):
    return _obs("databricks_sql", SQL_DBX, quarter, lambda: dbsql(SQL_DBX, {"region": region, "quarter": quarter}, tok))


def power_bi(region, quarter, model="model_governed"):
    assert C.region(region) and C.quarter(quarter)      # allow-list before the values reach DAX text
    q = DAX.format(region=region, quarter=quarter)
    return _obs("power_bi_dax", q, quarter, lambda: dax(q, CFG[model]))


def fabric_sql(region, quarter):
    return _obs("fabric_tsql", TSQL, quarter, lambda: tsql(TSQL, CFG["sql_endpoint_server"], "pca_uc_mirror", (region, quarter)))


ENGINES = {"databricks_sql": databricks, "power_bi_dax": power_bi, "fabric_tsql": fabric_sql}


def current_release():
    r = dbsql(f"SELECT * FROM {GOV}.release_manifest WHERE is_current")["rows"][0]
    return {k: r[k] for k in ("release_id", "ingest_cutoff_utc", "subscriptions_version", "churn_version", "snapshot_version")}


@lru_cache
def reference(release="2026-Q3-R1"):
    f = ROOT / f"results/reference_{release[-2:]}.json"
    d = json.loads(f.read_text())
    return d, sha(d)
