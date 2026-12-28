"""Recompute the frozen reference answers for both releases from the event history."""
import json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from pca.reference import calculate, load_parquet

for rel, table in (("R0", "fact_subscriptions_r0"), ("R1", "fact_subscriptions")):
    t = time.time()
    cells = calculate(*load_parquet(ROOT / "data/out", table))
    out = {f"{r}|{q}": c.summary() for (r, q), c in sorted(cells.items(), key=str)}
    (ROOT / f"results/reference_{rel}.json").write_text(json.dumps(out, indent=1))
    for q in ("2026-Q2", "2026-Q3"):
        c = cells["West", q]
        print(rel, q, f"{len(c.churned):,} / {len(c.eligible):,} = {c.rate:.4%}")
    print(rel, len(out), "cells", round(time.time() - t, 1), "s")
