"""Re-score saved answers without re-running agents. The first extraction is kept as extracted_v1."""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src"))
from pca.agents import extract
for f in sys.argv[1:]:
    p = ROOT / "results" / f; R = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines()]
    def fix(r):
        if r["answer"] and "Power BI" not in r["interface"]:
            r.setdefault("extracted_v1", r["extracted"]); r["extracted"] = extract(r)
        v = (r["extracted"] or {}).get("q3_rate_percent"); r["correct"] = None if v is None else abs(v - 4.2) <= .01; return r
    with ThreadPoolExecutor(8) as x: R = list(x.map(fix, R))
    p.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in R) + "\n", encoding="utf-8")
    for r in R:
        if r.get("extracted_v1") and r["extracted_v1"].get("q3_rate_percent") != r["extracted"].get("q3_rate_percent"): print(r["interface"], r["condition"], r["run"], r["extracted_v1"]["q3_rate_percent"], "->", r["extracted"]["q3_rate_percent"])
