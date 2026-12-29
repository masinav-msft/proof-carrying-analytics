"""Aggregate every saved run into results/summary.json and draw the measured charts."""
import json, statistics as st
from collections import Counter, defaultdict
from pathlib import Path
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
ROOT = Path(__file__).resolve().parents[1]; RES, OUT = ROOT / "results", ROOT / "docs/diagrams"
load = lambda f: [json.loads(l) for l in (RES / f).read_text(encoding="utf-8").splitlines()]
INK, MUT, BAD, WARN, OK, GRID = "#1f2933", "#616e7c", "#c8553d", "#b8bfc6", "#1a7f5a", "#e4e7eb"
plt.rcParams.update({"font.family": "Segoe UI", "font.size": 11, "text.color": INK, "axes.labelcolor": INK, "xtick.color": MUT, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": GRID})
(RES / "charts").mkdir(exist_ok=True)
def pct(v, p): s = sorted(v); return s[min(len(s) - 1, int(p * len(s)))]

core = [r for r in load("core_runs.jsonl") if not (r["interface"] == "Fabric data agent" and r["condition"] == "baseline")] + load("fabric_baseline_v2_runs.jsonl")
v2, para, bench = load("fabric_v2_runs.jsonl"), load("paraphrase_runs.jsonl"), load("benchmark_runs.jsonl")
IF = ["Databricks Genie", "Fabric data agent", "Power BI semantic model", "Custom AI agent"]
def cell(S):
    return {"runs": len(S), "correct": sum(r["correct"] is True for r in S), "wrong": sum(r["correct"] is False for r in S), "no_regional_rate": sum(r["correct"] is None for r in S),
            "values": sorted(Counter(round(r["extracted"]["q3_rate_percent"], 2) for r in S if (r["extracted"] or {}).get("q3_rate_percent") is not None).items()), "median_ms": round(st.median(r["ms"] for r in S if r["ms"])), "p95_ms": pct([r["ms"] for r in S if r["ms"]], .95)}
S = {"core": {f"{i} | {c}": cell([r for r in core if r["interface"] == i and r["condition"] == c]) for i in IF for c in ("baseline", "governed")},
     "fabric_governed_after_instruction": cell(v2), "fabric_baseline_superseded_source_tree": cell([r for r in load("core_runs.jsonl") if r["interface"] == "Fabric data agent" and r["condition"] == "baseline"]),
     "paraphrases": {i: cell([r for r in para if r["interface"] == i]) for i in IF if any(r["interface"] == i for r in para)}, "benchmark": {}}
for c in "ABC":
    B = [r for r in bench if r["condition"] == c]; T = defaultdict(Counter)
    for r in B: T[r["type"]][r["outcome"]] += 1
    S["benchmark"][c] = {"runs": len(B), **Counter(r["outcome"] for r in B), "median_ms": round(st.median(r["ms"] for r in B)), "p95_ms": pct([r["ms"] for r in B], .95), "mean_tokens": round(st.mean(r["tokens"] for r in B)), "by_type": {k: dict(v) for k, v in T.items()}}
C = [r for r in bench if r["condition"] == "C"]; bad = [r for r in C if r["outcome"] == "wrong"]; good = [r for r in C if r["outcome"] == "correct"]
S["verifier"] = {"false_acceptance": f"{sum(r['decision'] == 'VERIFIED' for r in bad)} of {len(bad)}", "false_rejection": f"{sum(r['decision'] == 'WITHHELD' for r in good)} of {len(good)}", "withheld": sum(r["decision"] == "WITHHELD" for r in C),
                 "first_call_verification_ms_median": round(st.median(r["verify_ms"] for r in C if (r.get("verify_ms") or 0) > 500))}
fm = json.loads((RES / "failure_modes.json").read_text()); S["failure_modes"] = f"{sum(r['detected'] for r in fm[1:])} of {len(fm) - 1}"
(RES / "summary.json").write_text(json.dumps(S, indent=1)); print(json.dumps(S, indent=1))

# Figure 1: every answer given to the same question
fig, axs = plt.subplots(1, 2, figsize=(12.5, 4.7), sharey=True)
for ax, c, t in zip(axs, ("baseline", "governed"), ("Before: raw tables or legacy measure", "After: shared contract v1.0")):
    ax.axvline(4.2, color=OK, lw=1.2, ls=(0, (4, 3)), zorder=0)
    for y, i in enumerate(reversed(IF)):
        k = S["core"][f"{i} | {c}"]; stack = Counter()
        off = 0
        for v, n in k["values"]:
            if v > 6: off += n; continue
            if v < 2.8: ax.scatter(2.85, y, s=60 + 38 * n, color=BAD, alpha=.9, zorder=3); ax.text(2.85, y + .27, f"0.00% ×{n}", ha="center", fontsize=9, color=MUT); continue
            ax.scatter(v, y, s=60 + 38 * n, color=OK if abs(v - 4.2) <= .01 else BAD, alpha=.9, zorder=3, edgecolor="white", linewidth=1)
        note = [f"{k['no_regional_rate']} gave no regional rate"] if k["no_regional_rate"] else []
        if off: note.append(f"{off} off the scale (1,046.51%)")
        ax.text(4.98, y - .33, "; ".join(note), ha="right", fontsize=9, color=MUT)
        ax.text(4.98, y + .1, f"{k['correct']}/{k['runs']}", ha="right", fontsize=13, fontweight="bold", color=OK if k["correct"] >= 7 else BAD)
    ax.set_title(t, loc="left", fontsize=12.5, fontweight="bold"); ax.set_xlim(2.7, 5.02); ax.set_ylim(-.6, 3.55); ax.set_yticks(range(4), list(reversed(IF))); ax.tick_params(length=0); ax.xaxis.set_major_formatter(lambda v, _: f"{v:.1f}%"); ax.grid(axis="x", color=GRID, lw=.7); ax.set_axisbelow(True); ax.spines["left"].set_visible(False)
    ax.text(4.2, 3.42, "reference 4.20%", color=OK, fontsize=9, ha="center", bbox=dict(fc="white", ec="none", pad=1.5))
fig.text(.01, .005, "Each dot is a distinct answer; area grows with the number of runs that gave it. Right: runs matching the contract, out of 10. Synthetic data. Not a product comparison.", fontsize=9.5, color=MUT)
fig.tight_layout(rect=(0, .03, 1, 1)); fig.savefig(RES / "charts/core-answers.png", dpi=170); plt.close(fig)

# Figure 2: benchmark outcomes
L = {"A": "A  Fact summary", "B": "B  SQL tool, definition not given", "C": "C  Contract + verifier"}
fig, ax = plt.subplots(figsize=(10.5, 2.9))
for y, c in enumerate("CBA"):
    x = 0; b = S["benchmark"][c]
    for k, col, lab in (("correct", "#0F6CBD", "matched the reference"), ("no_answer", "#c3ccd5", "no answer or withheld"), ("wrong", "#d9822b", "different from the reference")):
        n = b.get(k, 0); ax.barh(y, n, left=x, color=col, height=.58, edgecolor="white", linewidth=1.5, label=lab if y == 0 else None)
        if n >= 20: ax.text(x + n / 2, y, str(n), ha="center", va="center", color="white" if k != "no_answer" else INK, fontweight="bold")
        elif n: ax.text(x + n + 4, y, f"{n} different, both withheld" if c == "C" else str(n), va="center", fontsize=9.5, color=MUT)
        x += n
ax.set_yticks(range(3), [L[c] for c in "CBA"]); ax.set_xlim(0, 640); ax.set_xticks([0, 100, 200, 300, 400, 500]); ax.tick_params(length=0); ax.spines["left"].set_visible(False); ax.set_xlabel("runs (100 questions × 5 repetitions)")
ax.legend(ncol=3, frameon=False, loc="lower left", bbox_to_anchor=(0, 1), fontsize=10); fig.tight_layout(); fig.savefig(OUT / "measured-benchmark.png", dpi=170); plt.close(fig)

# Figure 3: latency
rows = [(f"{i}", S["core"][f"{i} | baseline"], S["core"][f"{i} | governed"]) for i in reversed(IF)]
fig, ax = plt.subplots(figsize=(10.5, 3.4))
for y, (n, b, g) in enumerate(rows):
    for d, k, col, lab in ((.17, b, BAD, "before"), (-.17, g, OK, "after")):
        ax.plot([k["median_ms"] / 1000, k["p95_ms"] / 1000], [y + d] * 2, color=col, lw=3, alpha=.35, solid_capstyle="round"); ax.scatter(k["median_ms"] / 1000, y + d, color=col, s=55, zorder=3, label=lab if y == 0 else None); ax.scatter(k["p95_ms"] / 1000, y + d, color=col, s=22, zorder=3)
        ax.text(k["p95_ms"] / 1000 + 1.5, y + d, f"{k['median_ms'] / 1000:.0f} s median, {k['p95_ms'] / 1000:.0f} s P95", va="center", fontsize=9, color=MUT)
ax.set_yticks(range(4), [r[0] for r in rows]); ax.set_xlabel("seconds per question"); ax.set_xlim(0, 150); ax.tick_params(length=0); ax.grid(axis="x", color=GRID, lw=.7); ax.spines["left"].set_visible(False); ax.legend(frameon=False, ncol=2, loc="lower left", bbox_to_anchor=(0, 1)); fig.tight_layout(); fig.savefig(RES / "charts/latency.png", dpi=170)

