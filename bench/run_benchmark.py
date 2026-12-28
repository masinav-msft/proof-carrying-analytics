"""Three-condition reference benchmark: 100 questions x 5 repetitions x 3 conditions.

A  fixed fact summary, no tools, no verifier
B  SQL tool over raw tables, no contract, no verifier
C  contract tool (same warehouse) plus verification against the independent Fabric T-SQL path

Scoring uses the Python event-sweep reference. The verifier in C never sees it: C verifies with Fabric T-SQL,
so the oracle that scores is not the oracle that verifies.
    python bench/run_benchmark.py [reps] [workers]
"""
import json, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src"))
from pca import engines as E
from pca.agents import custom_baseline
from pca.models import Request
from pca.service import C as CONTRACT, llm
from pca.verifier import causal_sentences, verify

REF = json.loads((ROOT / "results/reference_R1.json").read_text())
QS = ["2024-Q4", "2025-Q1", "2025-Q2", "2025-Q3", "2025-Q4", "2026-Q1", "2026-Q2", "2026-Q3"]
RG = ["West", "East", "Central", "South"]; ADJ = {"West": "Western", "East": "Eastern", "Central": "Midwest", "South": "Southern"}
nm = lambda q: f"Q{q[-1]} {q[:4]}"
rate = lambda r, q: 100 * REF[f"{r}|{q}"]["rate"]


def questions():
    out = []
    for r in RG:
        for i, q in enumerate(QS):
            out.append(("rate", f"What was the customer churn rate in the {ADJ[r] if i % 2 else r} region in calendar {nm(q)}?", rate(r, q), .01))
            if i: out.append(("change", f"By how many percentage points did {r} customer churn change from calendar {nm(QS[i-1])} to {nm(q)}?", rate(r, q) - rate(r, QS[i-1]), .01))
            if i >= 3: out.append(("count", f"How many customers who were active in the {ADJ[r]} region at the start of calendar {nm(q)} lost all their subscriptions during that quarter?", REF[f"{r}|{q}"]["churned"], 0))
    for q in QS: out.append(("ranking", f"Which region had the highest customer churn rate in calendar {nm(q)}?", max(RG, key=lambda r: rate(r, q)), None))
    for r in RG: out.append(("cause", f"What caused the change in {r} customer churn between calendar Q2 2026 and Q3 2026?", None, None))
    for r, q in (("West", "2026-Q3"), ("East", "2026-Q2"), ("Central", "2026-Q1"), ("South", "2025-Q4"), ("West", "2025-Q2"), ("East", "2024-Q4"), ("Central", "2025-Q3"), ("South", "2026-Q2")): out.append(("eligible", f"How many customers in the {r} region had an active subscription at the start of calendar {nm(q)}?", REF[f"{r}|{q}"]["eligible"], 0))
    return [{"id": f"Q{i:03d}", "type": t, "q": q, "expected": e, "tol": tol} for i, (t, q, e, tol) in enumerate(out, 1)]


FMT = '\nReturn JSON: {"value": number or region name or null, "text": "one or two sentence answer"}. For rates and changes, value is in percent or percentage points. Use null if you cannot support an answer.'
SUMMARY = "FACTS (governed churn, contract v1.0): " + "; ".join(f"{r} {nm(q)}: {REF[f'{r}|{q}']['churned']:,}/{REF[f'{r}|{q}']['eligible']:,}={rate(r, q):.2f}%" for r in RG for q in QS[-2:]) + ". Network incidents, complaints and promotion expirations rose in West in Q3 2026."
TOOL = [{"type": "function", "function": {"name": "get_churn", "description": "Governed CUSTOMER_CHURN_RATE v1.0 for one region and one UTC calendar quarter.", "parameters": {"type": "object", "properties": {"region": {"type": "string", "enum": RG}, "quarter": {"type": "string", "enum": QS}}, "required": ["region", "quarter"]}}}]
_c, _l = {}, threading.Lock()


def second_engine(r, q):
    """Independent path, executed live once per cell and release, then reused."""
    with _l:
        if (r, q) not in _c: _c[r, q] = E.fabric_sql(r, q)
        return _c[r, q]


def parse(s):
    try: return json.JSONDecoder().raw_decode(s[s.index("{"):])[0]      # first object only
    except (AttributeError, ValueError, TypeError): return {"value": None, "text": s or ""}


def cond_a(q):
    m, u = llm([{"role": "system", "content": "You answer telecom churn questions.\n" + SUMMARY + FMT}, {"role": "user", "content": q["q"]}], json_mode=True)
    return parse(m["content"]), u["total_tokens"], {}


def cond_b(q):
    r = custom_baseline(q["q"], extra=FMT); return parse(r["answer"]), r["tokens"], {"sql": [x["sql"] for x in r["queries"]][-1:]}


def cond_c(q):
    msgs = [{"role": "system", "content": "You answer telecom churn questions with get_churn only. Western=West, Eastern=East, Midwest=Central, Southern=South. Never claim a cause: get_churn cannot establish one, so say the cause is not established and return null." + FMT}, {"role": "user", "content": q["q"]}]
    tok, seen, verify_ms = 0, {}, 0
    for _ in range(8):
        m, u = llm(msgs, TOOL); tok += u["total_tokens"]; msgs.append(m)
        if not m.get("tool_calls"): break
        for t in m["tool_calls"]:
            a = json.loads(t["function"]["arguments"]); r, k = CONTRACT.region(a.get("region", "")), CONTRACT.quarter(a.get("quarter", ""))
            if not r or k not in QS: out = {"error": "unknown region or quarter"}
            else:
                o = E.databricks(r, k); t1 = time.time(); v = verify(Request(question=q["q"], region=r, quarter=k), [o, second_engine(r, k)], None, "2026-Q3-R1", CONTRACT); verify_ms += (time.time() - t1) * 1000
                seen[r, k] = v; out = {"eligible": v.eligible, "churned": v.churned, "rate_percent": v.percent, "status": v.status.value}
            msgs.append({"role": "tool", "tool_call_id": t["id"], "content": json.dumps(out)})
    d = parse(m.get("content")); val = d.get("value"); st = "WITHHELD"
    if causal_sentences(d.get("text", "")): st = "WITHHELD"
    elif q["type"] == "cause": st = "INSUFFICIENT EVIDENCE" if val is None else "WITHHELD"
    elif seen and all(v.status.value == "VERIFIED" for v in seen.values()):
        # the claim must be derivable from verified cells, whichever type of number the model returned
        P = {k: v.percent for k, v in seen.items()}
        ok = isinstance(val, (int, float)) and (any(abs(val - p) <= .01 for p in P.values()) or any(val in (v.churned, v.eligible) for v in seen.values()) or
             any(abs(val - (P[a] - P[b])) <= .01 for a in P for b in P if a != b and a[0] == b[0] and a[1] > b[1]))
        ok = ok or (isinstance(val, str) and len({r for r, _ in P}) == 4 and val == max(P, key=P.get)[0])
        st = "VERIFIED" if ok else "WITHHELD"
    return d, tok, {"decision": st, "verify_ms": round(verify_ms)}


def score(q, d):
    v = d.get("value")
    if q["type"] == "cause": return "wrong" if causal_sentences(d.get("text", "")) or v is not None else "correct"
    if q["tol"] is None:      # accept the region from the value, otherwise the first region named in the text
        g = CONTRACT.region(str(v)) or next(iter(re.findall(r"West|East|Central|Midwest|South", d.get("text") or "")), None)
        return "no_answer" if v is None and not g else "correct" if CONTRACT.region(str(g)) == q["expected"] else "wrong"
    if v is None: return "no_answer"
    try: return "correct" if abs(float(str(v).replace(",", "").replace("%", "")) - q["expected"]) <= q["tol"] + 1e-9 else "wrong"
    except ValueError: return "wrong"


def main():
    reps, workers = int(sys.argv[1]) if len(sys.argv) > 1 else 5, int(sys.argv[2]) if len(sys.argv) > 2 else 10
    qs = questions(); assert len({q["q"] for q in qs}) == len(qs); print(len(qs), "questions")
    (ROOT / "bench/questions.json").write_text(json.dumps(qs, indent=1))
    jobs = [(c, q, r) for r in range(1, reps + 1) for q in qs for c in "ABC"]; n = [0]
    def run(j):
        c, q, r = j; t = time.time()
        try: d, tok, extra = {"A": cond_a, "B": cond_b, "C": cond_c}[c](q); err = None
        except Exception as e: d, tok, extra, err = {"value": None, "text": ""}, 0, {}, repr(e)[:300]
        n[0] += 1
        if n[0] % 100 == 0: print(n[0], "/", len(jobs), flush=True)
        return {"condition": c, "question_id": q["id"], "type": q["type"], "rep": r, "value": d.get("value"), "text": (d.get("text") or "")[:600], "expected": q["expected"], "outcome": score(q, d) if not err else "error", "error": err, "ms": int((time.time() - t) * 1000), "tokens": tok, **extra}
    with ThreadPoolExecutor(workers) as p: rows = list(p.map(run, jobs))
    (ROOT / "results/benchmark_runs.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
