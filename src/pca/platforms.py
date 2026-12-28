"""Thin, read-mostly clients for Databricks SQL, Power BI DAX, Fabric T-SQL and Fabric REST.

Authentication is always the caller's Entra identity (AzureCliCredential locally,
managed identity in Azure). No keys or tokens are written to disk.
"""
import base64, json, struct, threading, time, uuid
from pathlib import Path
import requests
from azure.identity import AzureCliCredential

ROOT = Path(__file__).resolve().parents[2]
CFG_PATH = ROOT / "config.local.json"
CFG = json.loads(CFG_PATH.read_text()) if CFG_PATH.exists() else {}
DBX = "2ff814a6-3304-4ab8-85cb-cd0e6f879c1d/.default"
FABRIC = "https://api.fabric.microsoft.com/.default"
PBI = "https://analysis.windows.net/powerbi/api/.default"
SQLDB = "https://database.windows.net/.default"
AOAI = "https://cognitiveservices.azure.com/.default"
_cred, _cache, _lock = AzureCliCredential(process_timeout=60), {}, threading.Lock()


def save_cfg(**kw):
    CFG.update(kw)
    CFG_PATH.write_text(json.dumps(CFG, indent=2))


def token(scope):
    with _lock:
        t = _cache.get(scope)
        if not t or t.expires_on - time.time() < 300:
            t = _cache[scope] = _cred.get_token(scope)
        return t.token


class PlatformError(RuntimeError):
    pass


def _req(method, url, scope, tok=None, **kw):
    h = kw.pop("headers", {})
    h["Authorization"] = f"Bearer {tok or token(scope)}"
    for i in range(8):
        r = requests.request(method, url, headers=h, timeout=300, **kw)
        if r.status_code not in (429, 502, 503, 504):
            break
        time.sleep(min(60, float(r.headers.get("Retry-After", 2 ** i))))
    if r.status_code >= 400:
        raise PlatformError(f"{r.status_code} {method} {url.split('?')[0]}: {r.text[:900]}")
    return r


def dbx(method, path, tok=None, **kw):
    r = _req(method, CFG["databricks_host"] + path, DBX, tok, **kw)
    return r.json() if r.content else {}


def dbsql(sql, params=None, tok=None, schema=None):
    """Run one statement. Returns {rows, statement_id, ms}. Params are bound, never formatted."""
    t0 = time.time()
    body = {"warehouse_id": CFG["warehouse_id"], "statement": sql, "wait_timeout": "50s", "catalog": CFG["catalog"],
            "schema": schema or CFG["gov_schema"]}
    if params:
        body["parameters"] = [{"name": k, "value": str(v)} for k, v in params.items()]
    r = dbx("POST", "/api/2.0/sql/statements", tok, json=body)
    while r["status"]["state"] in ("PENDING", "RUNNING"):
        time.sleep(1)
        r = dbx("GET", f"/api/2.0/sql/statements/{r['statement_id']}", tok)
    if r["status"]["state"] != "SUCCEEDED":
        raise PlatformError(r["status"].get("error", {}).get("message", r["status"]["state"]))
    cols = [c["name"] for c in r["manifest"]["schema"].get("columns", [])]
    data, nxt = list(r.get("result", {}).get("data_array") or []), r.get("result", {}).get("next_chunk_internal_link")
    while nxt:
        c = dbx("GET", nxt, tok)
        data += c.get("data_array") or []
        nxt = c.get("next_chunk_internal_link")
    return {"rows": [dict(zip(cols, x)) for x in data], "statement_id": r["statement_id"], "ms": int((time.time() - t0) * 1000)}


def fabric(method, path, **kw):
    """Fabric REST call that follows long-running operations."""
    base = "https://api.fabric.microsoft.com/v1"
    r = _req(method, path if path.startswith("http") else base + path, FABRIC, headers={"x-ms-fabric-skill": "semantic-model-authoring"}, **kw)
    if r.status_code == 202 and r.headers.get("Location"):
        loc = r.headers["Location"]
        while True:
            time.sleep(min(10, int(r.headers.get("Retry-After", 3))))
            s = _req("GET", loc, FABRIC)
            j = s.json() if s.content else {}
            if j.get("status") in ("Succeeded", "Failed"):
                break
        if j["status"] == "Failed":
            raise PlatformError(json.dumps(j)[:1500])
        res = _req("GET", loc.rstrip("/") + "/result", FABRIC) if s.headers.get("Location", "").endswith("result") else s
        return res.json() if res.content else j
    return r.json() if r.content else {}


def fabric_items(kind=None):
    out, url = [], f"/workspaces/{CFG['fabric_workspace_id']}/items" + (f"?type={kind}" if kind else "")
    while url:
        j = fabric("GET", url); out += j["value"]; url = j.get("continuationUri")
    return out


def b64(x):
    return base64.b64encode((x if isinstance(x, str) else json.dumps(x, indent=2)).encode()).decode()


def upsert_item(kind, name, parts, fmt=None):
    d = {"parts": [{"path": p, "payload": b64(c), "payloadType": "InlineBase64"} for p, c in parts.items()]}
    if fmt:
        d["format"] = fmt
    w = CFG["fabric_workspace_id"]
    hit = [i for i in fabric_items(kind) if i["displayName"] == name]
    if hit:
        fabric("POST", f"/workspaces/{w}/items/{hit[0]['id']}/updateDefinition", json={"definition": d})
        return hit[0]["id"]
    body = {"displayName": name, "type": kind, "definition": d}
    if CFG.get("fabric_folder_id"):
        body["folderId"] = CFG["fabric_folder_id"]
    fabric("POST", f"/workspaces/{w}/items", json=body)
    return [i for i in fabric_items(kind) if i["displayName"] == name][0]["id"]


def dax(query, dataset_id):
    t0 = time.time()
    r = _req("POST", f"https://api.powerbi.com/v1.0/myorg/groups/{CFG['fabric_workspace_id']}/datasets/{dataset_id}/executeQueries", PBI,
             json={"queries": [{"query": query}], "serializerSettings": {"includeNulls": True}})
    j = r.json()
    if j.get("error") or j["results"][0].get("error"):
        raise PlatformError(json.dumps(j)[:800])
    rows = [{k.split("[")[-1].rstrip("]"): v for k, v in x.items()} for x in j["results"][0]["tables"][0].get("rows", [])]
    return {"rows": rows, "request_id": r.headers.get("RequestId") or str(uuid.uuid4()), "ms": int((time.time() - t0) * 1000)}


def tsql(query, server, database, params=()):
    import pyodbc
    t0 = time.time()
    raw = token(SQLDB).encode("utf-16-le")
    cn = pyodbc.connect(f"Driver={{ODBC Driver 18 for SQL Server}};Server={server};Database={database};Encrypt=yes;", attrs_before={1256: struct.pack("<I", len(raw)) + raw})
    try:
        cur = cn.cursor(); cur.execute(query, *params)
        cols = [c[0] for c in cur.description]
        rows = [dict(zip(cols, x)) for x in cur.fetchall()]
    finally:
        cn.close()
    return {"rows": rows, "ms": int((time.time() - t0) * 1000)}


