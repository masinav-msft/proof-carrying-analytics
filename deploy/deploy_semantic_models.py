"""Deploy two Direct Lake semantic models over the mirrored Unity Catalog tables."""
import sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src"))
from pca.platforms import CFG, PBI, PlatformError, _req, dax, dbsql, fabric, save_cfg, upsert_item

RAW, GOV = CFG["raw_schema"], CFG["gov_schema"]
SRC = f"https://onelake.dfs.fabric.microsoft.com/{CFG['fabric_workspace_id']}/{CFG['mirror_id']}"
T = "\t"


def table(name, schema, entity, cols, measures="", desc=""):
    o = [f"/// {desc}" if desc else "", f"table {name!r}" if " " in name else f"table {name}", measures.rstrip("\n")]
    for c, (typ, src, hidden, d) in cols.items():
        n = f"'{c}'" if " " in c else c
        o += ["", f"{T}/// {d}" if d else "", f"{T}column {n}", f"{T*2}dataType: {typ}"] + ([f"{T*2}isHidden"] if hidden else []) + [f"{T*2}summarizeBy: none", f"{T*2}sourceColumn: {src}"]
    n = f"'{name}'" if " " in name else name
    o += ["", f"{T}partition {n} = entity", f"{T*2}mode: directLake", f"{T*2}source", f"{T*3}entityName: {entity}", f"{T*3}schemaName: {schema}", f"{T*3}expressionSource: 'DirectLake - UC mirror'"]
    return "\n".join(x for x in o if x is not None and x != "" or x == "") + "\n"


def rel(i, a, b):
    return f"relationship r{i}\n{T}fromColumn: {a}\n{T}toColumn: {b}\n"


def deploy(name, tables, rels, desc):
    parts = {
        "definition.pbism": '{"version":"4.2","settings":{}}',
        "definition/database.tmdl": f"database\n{T}compatibilityLevel: 1604\n",
        "definition/model.tmdl": f"/// {desc}\nmodel Model\n{T}culture: en-US\n{T}defaultPowerBIDataSourceVersion: powerBI_V3\n{T}discourageImplicitMeasures\n\n" + "\n".join(f"ref table '{t}'" for t in tables) + "\n",
        "definition/expressions.tmdl": f"expression 'DirectLake - UC mirror' =\n{T*2}let\n{T*3}Source = AzureStorage.DataLake(\"{SRC}\", [HierarchicalNavigation=true])\n{T*2}in\n{T*3}Source\n",
        "definition/relationships.tmdl": "\n".join(rels)}
    for t, body in tables.items():
        parts[f"definition/tables/{t}.tmdl"] = body
    out = ROOT / "powerbi" / f"{name}.SemanticModel"
    for p, c in parts.items():
        f = out / p; f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(c.replace(CFG["fabric_workspace_id"], "<workspace-id>").replace(CFG["mirror_id"], "<mirrored-catalog-id>"), encoding="utf-8")
    i = upsert_item("SemanticModel", name, parts, "TMDL")
    refresh(i)
    return i


def refresh(i):
    """Reframe Direct Lake: point the model at the current Delta version of every table."""
    import time
    base = f"https://api.powerbi.com/v1.0/myorg/groups/{CFG['fabric_workspace_id']}/datasets/{i}/refreshes"
    _req("POST", base, PBI, json={"type": "full"})
    while True:
        time.sleep(4); s = _req("GET", base + "?$top=1", PBI).json()["value"][0]
        if s["status"] in ("Completed", "Failed"): print("  refresh", s["status"], s.get("serviceExceptionJson", "")); break


QCOLS = {"Quarter": ("string", "quarter_id", False, "UTC calendar quarter, for example 2026-Q3"), "Quarter Start": ("dateTime", "quarter_start_utc", False, ""),
         "Next Quarter Start": ("dateTime", "next_quarter_start_utc", False, "")}
M_GOV = """
	/// Customers active at quarter start (contract v1.0 population)
	measure 'Eligible Customers' = DISTINCTCOUNT(Cohort[Customer Id])
		formatString: #,0

	/// Eligible customers who lost every subscription during the quarter, counted once
	measure 'Churned Customers' = CALCULATE([Eligible Customers], Cohort[Is Churned] = 1) + 0
		formatString: #,0

	/// CUSTOMER_CHURN_RATE v1.0. The only approved churn rate.
	measure 'Customer Churn Rate' = DIVIDE([Churned Customers], [Eligible Customers])
		formatString: 0.00%

	/// Percentage-point change against the previous calendar quarter
	measure 'Churn Rate Change (pp)' =
			VAR q = SELECTEDVALUE('Calendar Quarter'[Quarter])
			VAR p = CALCULATE(MAX('Calendar Quarter'[Quarter]), REMOVEFILTERS('Calendar Quarter'), 'Calendar Quarter'[Quarter] < q)
			VAR prev = CALCULATE([Customer Churn Rate], REMOVEFILTERS('Calendar Quarter'), 'Calendar Quarter'[Quarter] = p)
			RETURN IF(NOT ISBLANK(prev), ([Customer Churn Rate] - prev) * 100)
		formatString: 0.00

	/// Data release behind the rows in the current filter context
	measure 'Release In Use' = MAX(Cohort[Release Id])
"""
M_SIG = """
	/// Events recorded for the signal
	measure 'Signal Events' = SUM('Signal Evidence'[Event Count])
		formatString: #,0

	/// Churners per 1,000 customer-days after exposure. Valid for one region, quarter and signal.
	measure 'Exposed Churners per 1000 Days' = SELECTEDVALUE('Signal Evidence'[Exposed Rate])
		formatString: 0.000

	/// Churners per 1,000 customer-days without exposure. Valid for one region, quarter and signal.
	measure 'Unexposed Churners per 1000 Days' = SELECTEDVALUE('Signal Evidence'[Unexposed Rate])
		formatString: 0.000
"""
M_LEG = """
	/// Distinct customers with a churn event in the period
	measure 'Lost Customers' = DISTINCTCOUNTNOBLANK('Churn Events'[Customer Id])
		formatString: #,0

	/// Customers with a live subscription at the end of the period
	measure 'Customer Base' =
			VAR e = MAX('Calendar Quarter'[Next Quarter Start])
			RETURN CALCULATE(DISTINCTCOUNT(Subscriptions[Customer Id]), REMOVEFILTERS('Calendar Quarter'),
				Subscriptions[Start] < e, Subscriptions[End] >= e || ISBLANK(Subscriptions[End]))
		formatString: #,0

	/// Churn percentage used in the monthly business review
	measure 'Churn %' = 
			VAR s = MIN('Calendar Quarter'[Quarter Start])
			VAR e = MAX('Calendar Quarter'[Next Quarter Start])
			VAR lost = CALCULATE([Lost Customers], 'Churn Events'[Event Time] >= s, 'Churn Events'[Event Time] < e)
			RETURN DIVIDE(lost, [Customer Base])
		formatString: 0.00%
"""


GOV_RELS = [rel(1, "Cohort.Region", "Region.Region"), rel(2, "Cohort.Plan", "Plan.Plan"), rel(3, "Cohort.Quarter", "'Calendar Quarter'.Quarter"),
               rel(4, "'Signal Evidence'.Region", "Region.Region"), rel(5, "'Signal Evidence'.Quarter", "'Calendar Quarter'.Quarter")]


def main():
    gov = {
        "Cohort": table("Cohort", GOV, "customer_quarter_snapshot", {"Customer Id": ("int64", "customer_id", True, ""), "Quarter": ("string", "quarter_id", True, ""),
                        "Region": ("string", "region_at_start", True, ""), "Plan": ("string", "plan_at_start", True, ""), "Is Churned": ("int64", "is_churned", True, ""),
                        "Release Id": ("string", "release_id", False, "Approved data release")}, M_GOV, "Governed churn cohort, one row per eligible customer and quarter"),
        "Region": table("Region", GOV, "dim_region", {"Region": ("string", "region_name", False, "Region at quarter start: West, East, Central, South")}),
        "Plan": table("Plan", GOV, "dim_plan", {"Plan": ("string", "plan_name", False, "Plan held at quarter start")}),
        "Signal Evidence": table("Signal Evidence", GOV, "churn_signal_evidence", {"Quarter": ("string", "quarter_id", True, ""), "Region": ("string", "region_name", True, ""),
                        "Signal": ("string", "signal", False, "PROMOTION_EXPIRY, COMPLAINT or NETWORK_INCIDENT"), "Event Count": ("int64", "event_count", False, "Events in the quarter"),
                        "Exposed Customers": ("int64", "exposed_customers", False, "Eligible customers exposed before any churn"), "Exposed Churned": ("int64", "exposed_churned", False, "Exposed customers who churned"),
                        "Unexposed Churned": ("int64", "unexposed_churned", False, ""), "Exposed Rate": ("double", "exposed_rate_per_1000_days", True, ""), "Unexposed Rate": ("double", "unexposed_rate_per_1000_days", True, "")}, M_SIG,
                        "Associations between signals and churn. Association is not causation."),
        "Calendar Quarter": table("Calendar Quarter", RAW, "dim_quarter", QCOLS)}
    g = deploy("pca_churn_governed", gov, GOV_RELS,
               "Governed implementation of CUSTOMER_CHURN_RATE v1.0")
    leg = {
        "Churn Events": table("Churn Events", RAW, "fact_churn", {"Customer Id": ("int64", "customer_id", True, ""), "Event Time": ("dateTime", "event_ts", False, ""), "Reason": ("string", "reason_code", False, "")}, M_LEG),
        "Subscriptions": table("Subscriptions", RAW, "fact_subscriptions", {"Customer Id": ("int64", "customer_id", True, ""), "Plan": ("string", "plan_name", False, ""), "Start": ("dateTime", "start_ts", False, ""), "End": ("dateTime", "end_ts", False, "")}),
        "Customer": table("Customer", RAW, "dim_customer", {"Customer Id": ("int64", "customer_id", True, ""), "Region": ("string", "current_region", False, ""), "Segment": ("string", "segment", False, "")}),
        "Calendar Quarter": table("Calendar Quarter", RAW, "dim_quarter", QCOLS)}
    l = deploy("pca_churn_legacy", leg, [rel(1, "'Churn Events'.'Customer Id'", "Customer.'Customer Id'"), rel(2, "Subscriptions.'Customer Id'", "Customer.'Customer Id'")],
               "Legacy churn report model, before the shared contract")
    save_cfg(model_governed=g, model_legacy=l)
    # failure mode 03: the governed model bound to a frozen R0 copy, like an import model whose refresh was missed
    dbsql(f"CREATE TABLE IF NOT EXISTS {GOV}.customer_quarter_snapshot_r0 AS SELECT * FROM {GOV}.customer_quarter_snapshot VERSION AS OF 0")
    try: fabric("POST", f"/workspaces/{CFG['fabric_workspace_id']}/mirroredAzureDatabricksCatalogs/{CFG['mirror_id']}/refreshCatalogMetadata")
    except PlatformError as e: print("  metadata refresh:", str(e)[:120])
    time.sleep(40)
    stale = {**gov, "Cohort": gov["Cohort"].replace("entityName: customer_quarter_snapshot", "entityName: customer_quarter_snapshot_r0")}
    save_cfg(model_stale=deploy("pca_churn_stale", stale, GOV_RELS, "Governed measures over the superseded release R0. Used only to test staleness detection."))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "refresh":
        refresh(CFG["model_governed"]); refresh(CFG["model_legacy"])
    else:
        main()
    print(dax("""EVALUATE SUMMARIZECOLUMNS('Calendar Quarter'[Quarter], TREATAS({"West"}, Region[Region]), TREATAS({"2026-Q2","2026-Q3"}, 'Calendar Quarter'[Quarter]),
      "eligible",[Eligible Customers],"churned",[Churned Customers],"rate",[Customer Churn Rate],"chg",[Churn Rate Change (pp)],"release",[Release In Use])""", CFG["model_governed"]))
    print(dax("""EVALUATE ADDCOLUMNS(FILTER(VALUES('Calendar Quarter'[Quarter]),[Quarter]>="2026-Q2"),"lost",CALCULATE([Churn %]*[Customer Base],Customer[Region]="West"),"base",CALCULATE([Customer Base],Customer[Region]="West"),"rate",CALCULATE([Churn %],Customer[Region]="West"))""", CFG["model_legacy"]))


