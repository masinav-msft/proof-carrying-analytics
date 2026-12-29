"""Controlled endpoint: resolve intent -> execute -> verify -> publish only what is supported.

    python -m pca.service "What was Western churn in Q3 2026, and why did it rise?"
"""
import json, re, sys, time
from concurrent.futures import ThreadPoolExecutor
import requests
from . import engines as E
from .evidence import LocalSigner, build
from .models import Contract, Request, Status
from .platforms import AOAI, CFG, dbsql, token
from .verifier import causal_sentences, unsupported_percentages, verify

C = Contract()


def llm(messages, tools=None, json_mode=False, temperature=None, max_tokens=900):
    body = {"messages": messages, "max_tokens": max_tokens}
    if temperature is not None: body["temperature"] = temperature
    if tools: body["tools"] = tools
    if json_mode: body["response_format"] = {"type": "json_object"}
    url = f"{CFG['openai_endpoint']}openai/deployments/{CFG['openai_deployment']}/chat/completions?api-version=2024-10-21"
    for i in range(8):
        r = requests.post(url, headers={"Authorization": f"Bearer {token(AOAI)}"}, json=body, timeout=180)
        if r.status_code not in (408, 429, 500, 502, 503): break
        time.sleep(min(40, float(r.headers.get("Retry-After", 2 ** i))))
    r.raise_for_status(); j = r.json()
    return j["choices"][0]["message"], j["usage"]


INTENT = """Resolve a churn question into JSON: {"region": West|East|Central|South|null, "quarter": "YYYY-Qn"|null, "compare_to": "YYYY-Qn"|null, "asks_why": bool, "calendar": "calendar"|"fiscal", "clarify": string|null}.
Western means West, Eastern East, Midwest Central, Southern South. Use calendar quarters unless the user says fiscal. If the region, quarter or year is missing, set clarify to a short question. Do not guess."""
DRAFT = """You explain verified churn results. Use only the numbers in FACTS and copy them exactly; do not compute new percentages.
Give the rate with counts and release, then the change in percentage points, then the plan detail, then the signal evidence. Signals are associations only.
Say plainly that the cause is not established. Write at most 140 words, no headings."""


def verified_cell(question, region, quarter, release, ref, ref_hash, signer, auth=None, persona="multi_region_analyst"):
    req = Request(question=question, region=region, quarter=quarter, persona=persona, contract_hash=C.hash, **({"authorized_regions": auth} if auth is not None else {}))
    if C.region(region) not in req.authorized_regions:
        obs = []
    else:
        with ThreadPoolExecutor(3) as p:
            obs = list(p.map(lambda f: f(region, quarter), E.ENGINES.values()))
    v = verify(req, obs, ref.get(f"{region}|{quarter}"), release["release_id"], C)
    return v, build(req, obs, v, release, ref_hash, signer)


def answer(question, persona="multi_region_analyst", auth=None):
    t0 = time.time(); signer = LocalSigner(); usage = 0
    m, u = llm([{"role": "system", "content": INTENT}, {"role": "user", "content": question}], json_mode=True, temperature=0); usage += u["total_tokens"]
    it = json.loads(m["content"]); region, q = C.region(it.get("region") or ""), C.quarter(it.get("quarter") or "")
    if it.get("clarify") or not region or not q or it.get("calendar") == "fiscal":
        return {"status": Status.INSUFFICIENT.value, "answer": it.get("clarify") or "Contract v1.0 covers UTC calendar quarters only. Please name a region and a calendar quarter.", "intent": it, "evidence": [], "ms": int((time.time() - t0) * 1000), "tokens": usage}
    try:
        rel = E.current_release(); ref, rh = E.reference(rel["release_id"])
    except Exception as ex:
        return {"status": Status.INSUFFICIENT.value, "answer": f"The answer is withheld because the approved release could not be read ({type(ex).__name__}).", "intent": it, "evidence": [], "ms": int((time.time() - t0) * 1000), "tokens": usage}
    qs = [q] + ([p] if (p := C.quarter(it.get("compare_to") or "")) and p != q else [])
    if it.get("asks_why") and len(qs) == 1:
        y, n = int(q[:4]), int(q[-1]); qs.append(f"{y - (n == 1)}-Q{4 if n == 1 else n - 1}")
    cells = [verified_cell(question, region, x, rel, ref, rh, signer, auth, persona) for x in qs]
    ev = [c[1] for c in cells]; st = [c[0].status for c in cells]
    if Status.DENIED in st:
        return {"status": Status.DENIED.value, "answer": "You are not authorized for this request.", "intent": it, "evidence": ev, "ms": int((time.time() - t0) * 1000), "tokens": usage}
    if any(s != Status.VERIFIED for s in st):
        w = next(s for s in st if s != Status.VERIFIED)
        return {"status": w.value, "answer": "The answer is withheld because verification failed. " + " ".join(r for c in cells for r in c[0].reasons), "intent": it, "evidence": ev, "ms": int((time.time() - t0) * 1000), "tokens": usage}
    a = cells[0][0]; facts = {"region": region, "release": rel["release_id"], q: {"eligible": a.eligible, "churned": a.churned, "rate_percent": f"{a.percent:.2f}"}}
    ok = [a.percent]; text = f"Customer churn in the {region} region was {a.percent:.2f}% in {q}: {a.churned:,} of {a.eligible:,} eligible customers (release {rel['release_id']}, contract v{C.version})."
    if len(cells) > 1:
        b = cells[1][0]; ok.append(b.percent); d = a.percent - b.percent
        facts[qs[1]] = {"eligible": b.eligible, "churned": b.churned, "rate_percent": f"{b.percent:.2f}"}; facts["change_pp"] = f"{d:+.2f}"
        text += f" In {qs[1]} it was {b.percent:.2f}% ({b.churned:,} of {b.eligible:,}), a change of {d:+.2f} percentage points."
    status, removed = Status.VERIFIED, []
    if it.get("asks_why"):
        plans = dbsql(f"SELECT plan_name, quarter_id, MEASURE(eligible_customers) e, MEASURE(churned_customers) c FROM {E.GOV}.churn_metrics WHERE region = :r AND quarter_id IN (:a, :b) GROUP BY ALL ORDER BY 1, 2", {"r": region, "a": q, "b": qs[1]})["rows"]
        sig = dbsql(f"SELECT * EXCEPT(region_name) FROM {E.GOV}.churn_signal_evidence WHERE region_name = :r AND quarter_id IN (:a, :b) ORDER BY signal, quarter_id", {"r": region, "a": q, "b": qs[1]})["rows"]
        facts["plans"] = [{**p, "rate_percent": f"{100 * int(p['c']) / int(p['e']):.2f}"} for p in plans]; facts["signals"] = [{**x, "association": "no customer-level exposure data" if not x["exposed_rate_per_1000_days"] else f"{float(x['exposed_rate_per_1000_days']) / float(x['unexposed_rate_per_1000_days']):.1f}x the unexposed rate" + (" (treat as no meaningful association)" if float(x["exposed_rate_per_1000_days"]) / float(x["unexposed_rate_per_1000_days"]) < 1.25 else "")} for x in sig]
        ok += [100 * int(p["c"]) / int(p["e"]) for p in plans]
        m, u = llm([{"role": "system", "content": DRAFT}, {"role": "user", "content": "FACTS:\n" + json.dumps(facts) + "\nQUESTION: " + question}], temperature=0); usage += u["total_tokens"]
        removed = list(dict.fromkeys(causal_sentences(m["content"]) + [s for s in re.split(r"(?<=[.!?])\s+", m["content"]) if unsupported_percentages(s, ok)]))
        text = m["content"]
        for s in removed: text = text.replace(s, "").strip()
        if f"{a.percent:.2f}%" not in text: text = f"Customer churn in the {region} region was {a.percent:.2f}% in {q} ({a.churned:,} of {a.eligible:,}). " + text
        text += " Cause: INSUFFICIENT EVIDENCE. The signals are associations, not proof."
        status = Status.PARTIAL
    return {"status": status.value, "claims": {"rate": "VERIFIED", **({"comparison": "VERIFIED"} if len(cells) > 1 else {}), **({"cause": "INSUFFICIENT EVIDENCE"} if it.get("asks_why") else {})},
            "answer": text, "removed_sentences": removed, "intent": it, "evidence": ev, "ms": int((time.time() - t0) * 1000), "tokens": usage}


if __name__ == "__main__":
    r = answer(" ".join(sys.argv[1:])); print(json.dumps({k: v for k, v in r.items() if k != "evidence"}, indent=2))
    for e in r["evidence"]: print(json.dumps(e, indent=2))

