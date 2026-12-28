"""Create the Fabric mirrored Unity Catalog item (metadata mirror; the data stays in ADLS)."""
import sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src"))
from pca.platforms import CFG, fabric, save_cfg, upsert_item

W = CFG["fabric_workspace_id"]
mid = upsert_item("MirroredAzureDatabricksCatalog", "pca_uc_mirror", {"definition.json": {
    "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/mirroredAzureDatabricksCatalog/definition/mirroredAzureDatabricksCatalogDefinition/1.0.0/schema.json",
    "catalogName": CFG["catalog"], "databricksWorkspaceConnectionId": CFG["fabric_databricks_connection_id"], "autoSync": "Enabled",
    "mirroringMode": "Partial", "mirrorConfiguration": {"schemas": [{"name": CFG["raw_schema"], "mirroringMode": "Full"}, {"name": CFG["gov_schema"], "mirroringMode": "Full"}]}}})
save_cfg(mirror_id=mid)
for _ in range(30):
    p = fabric("GET", f"/workspaces/{W}/mirroredAzureDatabricksCatalogs/{mid}")["properties"]
    ep = p.get("sqlEndpointProperties") or {}
    print(p.get("mirrorStatus"), ep.get("provisioningStatus") , p.get("syncDetails"))
    if ep.get("connectionString") and ep.get("id"): break
    time.sleep(10)
save_cfg(sql_endpoint_server=ep["connectionString"], sql_endpoint_id=ep["id"])
