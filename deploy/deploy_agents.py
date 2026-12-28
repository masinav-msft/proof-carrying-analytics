"""Create baseline and governed agents on both platforms (idempotent)."""
import json, sys, uuid
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src"))
from pca.platforms import CFG, b64, dax, dbsql, dbx, fabric, save_cfg, tsql, upsert_item

CAT, RAW, GOV, W = CFG["catalog"], CFG["raw_schema"], CFG["gov_schema"], CFG["fabric_workspace_id"]
Q = "What was the customer churn rate in the Western region during Q3 2026, and why did it increase compared with Q2 2026?"
RULES = """CUSTOMER_CHURN_RATE version 1.0 is the only approved churn metric. Use the governed churn measures; never recompute churn from other columns.
Population: customers active at quarter start. Churn event: first loss of all active subscriptions in the quarter, counted once.
Quarters are UTC calendar quarters. Q3 2026 is 2026-Q3 (1 July to 1 October 2026, end excluded). Never use fiscal quarters unless asked.
Western and West are the same region. Region means region at quarter start.
Always state eligible customers, churned customers, the rate to two decimals and the release id.
Always give the overall regional rate first, before any plan breakdown.
For a comparison, report the change in percentage points and break it down by plan.
For why questions, describe signal evidence as association only. Compare exposed and unexposed churners per 1,000 customer-days. Never say a signal caused churn. State that the cause is not established.""".splitlines()
RAW_TABLES = ["customer_region_history", "dim_customer", "dim_quarter", "dim_region_alias", "fact_churn", "fact_customer_complaints", "fact_network_incidents", "fact_promotion_expirations", "fact_subscriptions"]
nid = lambda: uuid.uuid4().hex


def genie(key, title, desc, space):
    me = dbx("GET", "/api/2.0/preview/scim/v2/Me")["userName"]; path = f"/Workspace/Users/{me}/pca"
    dbx("POST", "/api/2.0/workspace/mkdirs", json={"path": path})
    body = {"warehouse_id": CFG["warehouse_id"], "title": title, "description": desc, "serialized_space": json.dumps(space)}
    if CFG.get(key): dbx("PATCH", f"/api/2.0/genie/spaces/{CFG[key]}", json=body)
    else: save_cfg(**{key: dbx("POST", "/api/2.0/genie/spaces", json={**body, "parent_path": path})["space_id"]})
    print(title, CFG[key]); (ROOT / "deploy/definitions").mkdir(exist_ok=True)
    (ROOT / f"deploy/definitions/{key}.json").write_text(json.dumps(space, indent=2).replace(CAT, "<catalog>"))


def data_agent(key, name, folder, ds, instructions):
    S = "https://developer.microsoft.com/json-schemas/fabric/item/dataAgent/definition"
    stage = {"$schema": f"{S}/stageConfiguration/1.0.0/schema.json", "aiInstructions": instructions}
    ds = {"$schema": f"{S}/dataSource/1.0.0/schema.json", "workspaceId": W, "metadata": {}, "userDescription": None, **ds}
    parts = {"Files/Config/data_agent.json": {"$schema": f"{S}/dataAgent/2.1.0/schema.json"}, "Files/Config/publish_info.json": {"$schema": f"{S}/publishInfo/1.0.0/schema.json", "description": name}}
    for st in ("draft", "published"):
        parts[f"Files/Config/{st}/stage_config.json"] = stage; parts[f"Files/Config/{st}/{folder}/datasource.json"] = ds
    save_cfg(**{key: upsert_item("DataAgent", name, parts)}); print(name, CFG[key])
    (ROOT / f"deploy/definitions/{key}.json").write_text(json.dumps({"stage": stage, "datasource": ds}, indent=2).replace(W, "<workspace-id>").replace(ds["artifactId"], "<item-id>"))


def el(name, typ, children=(), sel=True, **k):
    return {"id": str(uuid.uuid4()), "is_selected": sel, "display_name": name, "type": typ, "description": None, "children": list(children), **k}


def main():
    genie("genie_baseline", "Churn Lab - Baseline (raw tables)", "Raw operational tables. No shared metric definition. Synthetic data.", {"version": 2,
        "config": {"sample_questions": [{"id": nid(), "question": [Q]}]}, "data_sources": {"tables": [{"identifier": f"{CAT}.{RAW}.{t}"} for t in RAW_TABLES]}})
    genie("genie_governed", "Churn Lab - Governed (contract v1.0)", "Governed metric view CUSTOMER_CHURN_RATE v1.0. Synthetic data.", {"version": 2,
        "config": {"sample_questions": [{"id": nid(), "question": [Q]}]},
        "data_sources": {"tables": [{"identifier": f"{CAT}.{GOV}.churn_signal_evidence"}], "metric_views": [{"identifier": f"{CAT}.{GOV}.churn_metrics"}]},
        "instructions": {"text_instructions": [{"id": nid(), "content": [r + "\n" for r in RULES]}]}})
    cols = tsql("SELECT TABLE_NAME t, COLUMN_NAME c, DATA_TYPE d FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA=? ORDER BY 1, ORDINAL_POSITION", CFG["sql_endpoint_server"], "pca_uc_mirror", (RAW,))["rows"]
    tabs = [el(t, "mirrored_database.table", [el(r["c"], "mirrored_database.column", data_type=r["d"]) for r in cols if r["t"] == t]) for t in RAW_TABLES]
    data_agent("fabric_agent_baseline", "pca_agent_baseline", "mirrored-azure-databricks-pca_uc_mirror",
               {"artifactId": CFG["mirror_id"], "displayName": "pca_uc_mirror", "type": "mirrored_azure_databricks_catalog", "dataSourceInstructions": None, "elements": [el("Schemas", "schema_grouping", [el(RAW, "mirrored_database.schema", [el("Tables", "table_grouping", tabs, sel=False)])], sel=False)]}, None)
    c = dax("EVALUATE SELECTCOLUMNS(INFO.VIEW.COLUMNS(),\"t\",[Table],\"c\",[Name],\"d\",[DataType])", CFG["model_governed"])["rows"]
    m = dax("EVALUATE SELECTCOLUMNS(INFO.VIEW.MEASURES(),\"t\",[Table],\"c\",[Name])", CFG["model_governed"])["rows"]
    tabs = [el(t, "semantic_model.table", [el(r["c"], "semantic_model.column", data_type=r["d"]) for r in c if r["t"] == t and not r["c"].startswith("RowNumber")] +
               [el(r["c"], "semantic_model.measure") for r in m if r["t"] == t]) for t in dict.fromkeys(r["t"] for r in c)]
    data_agent("fabric_agent_governed", "pca_agent_governed", "semantic-model-pca_churn_governed",
               {"artifactId": CFG["model_governed"], "displayName": "pca_churn_governed", "type": "semantic_model", "dataSourceInstructions": None, "elements": tabs}, "\n".join(RULES))


if __name__ == "__main__":
    main()



