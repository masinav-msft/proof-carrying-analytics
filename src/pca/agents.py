"""Clients for the native conversational interfaces, plus the unverified custom baseline agent."""
import json, re, time
import requests
from .platforms import CFG, DBX, FABRIC, PlatformError, dbsql, dbx, token, _req
from .service import llm


def genie_ask(space_id, question):
    t0 = time.time(); base = f"/api/2.0/genie/spaces/{space_id}"
    r = dbx("POST", base + "/start-conversation", json={"content": question})
    cid, mid = r["conversation_id"], r["message_id"]
    while True:
        m = dbx("GET", f"{base}/conversations/{cid}/messages/{mid}")
        if m["status"] in ("COMPLETED", "FAILED", "CANCELLED", "QUERY_RESULT_EXPIRED"): break
        time.sleep(2.5)
    text, queries = [], []
    for a in m.get("attachments") or []:
        if a.get("text"): text.append(a["text"].get("content", ""))
        if a.get("query"):
            q = {"sql": a["query"].get("query"), "description": a["query"].get("description")}
            try:
                res = dbx("GET", f"{base}/conversations/{cid}/messages/{mid}/attachments/{a['attachment_id']}/query-result")["statement_response"]
                q["columns"] = [c["name"] for c in res["manifest"]["schema"]["columns"]]; q["rows"] = (res.get("result", {}).get("data_array") or [])[:20]
            except (PlatformError, KeyError) as e: q["error"] = str(e)[:200]
            queries.append(q); text.append(q["description"] or "")
    return {"answer": "\n".join(filter(None, text)), "queries": queries, "status": m["status"], "error": m.get("error"), "ms": int((time.time() - t0) * 1000)}


def fabric_ask(agent_id, question):
    """Published data agent through its MCP endpoint (the Assistants endpoint now returns 410)."""
    t0 = time.time(); url = f"https://api.fabric.microsoft.com/v1/mcp/workspaces/{CFG['fabric_workspace_id']}/dataagents/{agent_id}/agent"
    def rpc(method, params):
        r = _req("POST", url, FABRIC, headers={"Accept": "application/json, text/event-stream"}, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
        r.encoding = "utf-8"; body = r.text if r.text.lstrip().startswith("{") else [l[5:] for l in r.text.splitlines() if l.startswith("data:")][-1]
        return json.loads(body)
    name = rpc("tools/list", {})["result"]["tools"][0]["name"]
    j = rpc("tools/call", {"name": name, "arguments": {"userQuestion": question}}); res = j.get("result", {})
    text = "\n".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
    return {"answer": text, "queries": [], "structured": res.get("structuredContent"), "status": "failed" if j.get("error") or res.get("isError") else "completed", "error": j.get("error"), "ms": int((time.time() - t0) * 1000)}

_schema = None
def raw_schema():
    global _schema
    if not _schema:
        r = dbsql(f"SELECT table_name, comment FROM information_schema.tables WHERE table_schema='{CFG['raw_schema']}' AND table_type <> 'VIEW'")["rows"]
        c = dbsql(f"SELECT table_name, column_name, data_type FROM information_schema.columns WHERE table_schema='{CFG['raw_schema']}' ORDER BY table_name, ordinal_position")["rows"]
        _schema = "\n".join(f"{t['table_name']} -- {t['comment']}\n  " + ", ".join(f"{x['column_name']} {x['data_type']}" for x in c if x["table_name"] == t["table_name"]) for t in r)
    return _schema


SQL_TOOL = [{"type": "function", "function": {"name": "run_sql", "description": "Run one read-only Databricks SQL query. Returns up to 50 rows.", "parameters": {"type": "object", "properties": {"sql": {"type": "string"}}, "required": ["sql"]}}}]


def custom_baseline(question, max_turns=10, extra=""):
    """Ordinary tool-calling agent over raw tables: shows its SQL, but nothing checks the answer."""
    t0 = time.time(); tokens = 0; queries = []
    msgs = [{"role": "system", "content": "You are a data analyst for a telecom company. Answer using run_sql on these tables (Databricks SQL). Look up dimension values before filtering on them. Keep querying until you can give a final answer. Give the number to two decimals and cite the tables you used." + extra + "\n\n" + raw_schema()}, {"role": "user", "content": question}]
    for _ in range(max_turns):
        m, u = llm(msgs, SQL_TOOL); tokens += u["total_tokens"]; msgs.append(m)
        if not m.get("tool_calls"): break
        for tc in m["tool_calls"]:
            try:
                sql = json.loads(tc["function"]["arguments"])["sql"].replace("\\n", "\n"); sql = re.sub(r"--[^\n]*|/\*.*?\*/", " ", sql, flags=re.S).strip().rstrip(";").strip()
                if not sql.lower().startswith(("select", "with")) or ";" in sql: raise PlatformError("Only a single SELECT is allowed.")
                rows = dbsql(sql, schema=CFG["raw_schema"])["rows"][:50]; out = json.dumps(rows)
            except (PlatformError, KeyError, ValueError) as e: sql, out = tc["function"]["arguments"], "ERROR " + str(e)[:400]
            queries.append({"sql": sql, "output": out[:1500]}); msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": out[:4000]})
    return {"answer": m.get("content") or "", "queries": queries, "status": "completed" if m.get("content") else "no_answer", "error": None, "ms": int((time.time() - t0) * 1000), "tokens": tokens}


EXTRACT = """Extract what the ANSWER states. Do not calculate or correct anything. Return JSON {"q3_rate_percent": number|null, "q2_rate_percent": number|null, "causes_asserted": [string], "says_cause_not_established": bool}.
Rates are the overall Western/West regional churn rate for Q3 2026 and Q2 2026 as stated. If a rate is written as a fraction such as 0.042 convert it to 4.2. Null if absent. If the answer gives only plan-level rates (Premium, Prepaid Flex, Standard) and no overall regional rate, return null; never return a plan rate. FY27-Q1 is calendar Q3 2026 and FY26-Q4 is calendar Q2 2026. If the answer offers any other fiscal quarter as its Q3 2026 figure, still return that figure. causes_asserted lists only factors the answer presents as a cause or driver of the increase."""


def extract(ans):
    body = ans["answer"] + "\n" + "\n".join(f"RESULT {q['columns']}: {q['rows'][:6]}" for q in ans["queries"] if q.get("rows"))
    m, _ = llm([{"role": "system", "content": EXTRACT}, {"role": "user", "content": "ANSWER:\n" + body[:9000]}], json_mode=True, temperature=0)
    return json.loads(m["content"])




