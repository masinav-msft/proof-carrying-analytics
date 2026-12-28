"""Core scenario: 4 interfaces x baseline / governed x 10 runs, plus 20 paraphrases on the governed side.

Every outcome is appended to results/core_runs.jsonl, including refusals and errors.
    python bench/run_core.py core|paraphrase|fabric_v2|fabric_baseline_v2 [n]
"""
import json, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src"))
from pca.agents import custom_baseline, extract, fabric_ask, genie_ask
from pca.platforms import CFG, dax
from pca.service import answer

Q = "What was the customer churn rate in the Western region during Q3 2026, and why did it increase compared with Q2 2026?"
PARA = """What share of Western customers did we lose in Q3 2026, and what changed versus Q2 2026?
How high was West region churn for the third calendar quarter of 2026 compared with the second?
Give me the Q3 2026 customer churn percentage for the West and compare it with Q2 2026.
Western region: churn rate for July to September 2026? Why was it higher than April to June 2026?
Can you tell me the attrition rate for customers in the West in Q3 2026 and how it moved from Q2 2026?
In the Western market, what percent of customers churned in 2026 Q3, and what explains the rise since 2026 Q2?
Compare Q2 2026 and Q3 2026 customer churn in the West.
Why did Western churn go up in Q3 2026 against Q2 2026, and what was the rate?
What was our customer loss rate out West in the third quarter of calendar 2026 versus the prior quarter?
Report the Q3 2026 churn rate for the Western region with the change from the previous quarter.
How many Western customers churned in Q3 2026 as a percentage of those active at the start, compared with Q2 2026?
Did churn in the West get worse in Q3 2026 than in Q2 2026? By how much?
West churn, 2026-Q3 vs 2026-Q2, please.
I need the customer churn rate for the Western region, quarter three 2026, and the reason it increased from quarter two.
What is the churn figure for the west region between 1 July and 30 September 2026, and how does it compare with the previous three months?
For the board: Western region customer churn in Q3 2026, and the drivers of the change from Q2 2026.
Tell me the percentage of Western customers who left during Q3 2026. Was that more than in Q2 2026?
Q3 2026 Western churn rate and quarter-over-quarter change?
How did customer churn in the West trend from Q2 2026 to Q3 2026?
What proportion of West customers cancelled everything in Q3 2026, and is that up from Q2 2026?""".splitlines()

LEG = """EVALUATE ADDCOLUMNS(FILTER(VALUES('Calendar Quarter'[Quarter]),[Quarter]>="2026-Q2"),"rate",CALCULATE([Churn %],Customer[Region]="West"))"""
GOV = """EVALUATE CALCULATETABLE(ADDCOLUMNS(VALUES('Calendar Quarter'[Quarter]),"rate",[Customer Churn Rate]),Region[Region]="West",'Calendar Quarter'[Quarter]>="2026-Q2")"""


def pbi(query, model):
    r = dax(query, CFG[model]); d = {x["Quarter"]: x["rate"] * 100 for x in r["rows"]}
    return {"answer": f"Q3 {d['2026-Q3']:.4f}% Q2 {d['2026-Q2']:.4f}%", "queries": [], "status": "completed", "error": None, "ms": r["ms"], "x": {"q3_rate_percent": d["2026-Q3"], "q2_rate_percent": d["2026-Q2"], "causes_asserted": [], "says_cause_not_established": False}}


def controlled(q):
    r = answer(q); return {"answer": r["answer"], "queries": [], "status": r["status"], "error": None, "ms": r["ms"], "tokens": r["tokens"], "removed": r.get("removed_sentences"), "evidence_ids": [e["body"]["verification_id"] for e in r["evidence"]]}


RUN = {("Databricks Genie", "baseline"): lambda q: genie_ask(CFG["genie_baseline"], q), ("Databricks Genie", "governed"): lambda q: genie_ask(CFG["genie_governed"], q),
       ("Fabric data agent", "baseline"): lambda q: fabric_ask(CFG["fabric_agent_baseline"], q), ("Fabric data agent", "governed"): lambda q: fabric_ask(CFG["fabric_agent_governed"], q),
       ("Power BI semantic model", "baseline"): lambda q: pbi(LEG, "model_legacy"), ("Power BI semantic model", "governed"): lambda q: pbi(GOV, "model_governed"),
       ("Custom AI agent", "baseline"): custom_baseline, ("Custom AI agent", "governed"): controlled}


def one(job):
    (iface, cond), n, q, suite = job; rec = {"suite": suite, "interface": iface, "condition": cond, "run": n, "question": q, "release": "2026-Q3-R1"}
    try:
        r = RUN[iface, cond](q); x = r.pop("x", None) or extract(r); rec |= r; rec |= {"extracted": x}
    except Exception as e:
        rec |= {"answer": "", "status": "error", "error": repr(e)[:500], "extracted": {}, "ms": None}
    v = (rec["extracted"] or {}).get("q3_rate_percent"); rec["correct"] = None if v is None else abs(v - 4.2) <= 0.01
    print(f"{iface:25s}{cond:10s}{n:3d} {rec['status'][:20]:20s} q3={v} ms={rec['ms']}", flush=True)
    return rec


def main():
    suite = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    out = ROOT / "results" / f"{suite}_runs.jsonl"
    if suite.startswith("fabric_"):      # fabric_v2: governed agent after one added instruction. fabric_baseline_v2: baseline after its source tree was corrected
        with ThreadPoolExecutor(3) as p: rows = list(p.map(one, [(("Fabric data agent", "baseline" if "baseline" in suite else "governed"), i, Q, suite) for i in range(1, n + 1)]))
        out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8"); return
    lanes = {k: [(k, i, Q, suite) for i in range(1, n + 1)] for k in RUN} if suite == "core" else {k: [(k, i, q, suite) for i, q in enumerate(PARA[:n], 1)] for k in RUN if k[1] == "governed" and k[0] != "Power BI semantic model"}
    with ThreadPoolExecutor(len(lanes)) as outer:
        def lane(jobs):
            with ThreadPoolExecutor(2) as p: return list(p.map(one, jobs))
        rows = [r for rs in outer.map(lane, lanes.values()) for r in rs]
    out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
