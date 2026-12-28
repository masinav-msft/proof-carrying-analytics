"""Persona test with real identities: two temporary Entra service principals, removed at the end.

west_only     may read the secured view, and policy limits it to West
unauthorized  can sign in to the workspace but has no data grant
Secrets live in process memory only.
"""
import json, subprocess, sys, time
from pathlib import Path
import requests
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src"))
from pca.platforms import CFG, DBX, PlatformError, dbsql, dbx

AZ = "az.cmd" if sys.platform == "win32" else "az"
az = lambda *a: subprocess.run([AZ, *a, "-o", "json"], capture_output=True, text=True, check=True).stdout
CAT, GOV, SEC = CFG["catalog"], CFG["gov_schema"], "pca_sec"
Q = {"all_regions_2026Q3": f"SELECT count(DISTINCT customer_id) eligible, count(DISTINCT CASE WHEN is_churned=1 THEN customer_id END) churned, array_join(array_sort(collect_set(region_at_start)), ',') regions FROM {SEC}.customer_quarter_secure WHERE quarter_id='2026-Q3'",
     "east_2026Q3": f"SELECT count(DISTINCT customer_id) eligible, count(DISTINCT CASE WHEN is_churned=1 THEN customer_id END) churned, '' regions FROM {SEC}.customer_quarter_secure WHERE quarter_id='2026-Q3' AND region_at_start='East'"}
out, made = {}, []
me = dbx("GET", "/api/2.0/preview/scim/v2/Me")["userName"]; tenant = json.loads(az("account", "show"))["tenantId"]
dbsql(f"CREATE SCHEMA IF NOT EXISTS {SEC} COMMENT 'PCA POC: persona policy and secured view'", schema="default")
dbsql(f"CREATE OR REPLACE TABLE {SEC}.persona_scope (principal STRING, region_name STRING)")
dbsql(f"CREATE OR REPLACE VIEW {SEC}.customer_quarter_secure AS SELECT s.* FROM {GOV}.customer_quarter_snapshot s WHERE EXISTS (SELECT 1 FROM {SEC}.persona_scope p WHERE p.principal = current_user() AND p.region_name = s.region_at_start)")
for r in ("West", "East", "Central", "South"): dbsql(f"INSERT INTO {SEC}.persona_scope VALUES ('{me}', '{r}')")


def probe(tok):
    r = {}
    for k, q in Q.items():
        try: r[k] = dbsql(q, tok=tok)["rows"][0]
        except PlatformError as e: r[k] = {"error": str(e).splitlines()[0][:160]}
    try: r["bypass_base_table"] = dbsql(f"SELECT count(*) n FROM {GOV}.customer_quarter_snapshot", tok=tok)["rows"][0]
    except PlatformError as e: r["bypass_base_table"] = {"error": str(e).splitlines()[0][:160]}
    return r


try:
    out["multi_region"] = probe(None)
    for persona in ("west_only", "unauthorized"):
        app = json.loads(az("ad", "app", "create", "--display-name", f"pca-lab-{persona}"))["appId"]; made.append([app, None])
        az("ad", "sp", "create", "--id", app); sec = json.loads(az("ad", "app", "credential", "reset", "--id", app, "--years", "1"))["password"]
        sp = dbx("POST", "/api/2.0/preview/scim/v2/ServicePrincipals", json={"schemas": ["urn:ietf:params:scim:schemas:core:2.0:ServicePrincipal"], "applicationId": app, "displayName": f"pca-lab-{persona}", "entitlements": [{"value": "databricks-sql-access"}]}); made[-1][1] = sp["id"]
        dbx("PATCH", f"/api/2.0/permissions/warehouses/{CFG['warehouse_id']}", json={"access_control_list": [{"service_principal_name": app, "permission_level": "CAN_USE"}]})
        if persona == "west_only":
            dbsql(f"INSERT INTO {SEC}.persona_scope VALUES ('{app}', 'West')")
            dbsql(f"GRANT USE SCHEMA ON SCHEMA {SEC} TO `{app}`"); dbsql(f"GRANT SELECT ON VIEW {SEC}.customer_quarter_secure TO `{app}`")
        for _ in range(12):
            t = requests.post(f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token", data={"grant_type": "client_credentials", "client_id": app, "client_secret": sec, "scope": DBX}, timeout=60).json()
            if "access_token" in t: break
            time.sleep(10)
        time.sleep(15); out[persona] = probe(t["access_token"]); sec = t = None
finally:
    for app, sp in made:
        if sp: dbx("DELETE", f"/api/2.0/preview/scim/v2/ServicePrincipals/{sp}")
        az("ad", "app", "delete", "--id", app)
    dbsql(f"DELETE FROM {SEC}.persona_scope WHERE principal <> '{me}'")
    print("removed", len(made), "temporary identities")
txt = json.dumps(out, indent=1)
for app, _ in made: txt = txt.replace(app, "<persona-app-id>")
(ROOT / "results/persona_runs.json").write_text(txt.replace(me, "<admin>")); print(txt)
