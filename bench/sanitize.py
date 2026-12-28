"""Remove tenant identifiers from saved logs. Run before every commit."""
import json, re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; cfg = json.loads((ROOT / "config.local.json").read_text())
sub = {v: f"<{k}>" for k, v in cfg.items() if isinstance(v, str) and len(v) > 12 and k not in ("openai_deployment",)}
sub[cfg["databricks_host"].split("//")[1]] = "<databricks_host>"; sub[cfg["databricks_host"].split("adb-")[1].split(".")[0]] = "<databricks_workspace_id>"
sub[cfg["openai_endpoint"].split("//")[1].split(".")[0]] = "<openai_resource>"
PAT = [(re.compile(r"resp_[A-Za-z0-9]{12,}"), "<response_id>"), (re.compile(r"[\w.+-]+@[\w-]+\.onmicrosoft\.com", re.I), "<user>")]
for f in [*ROOT.glob("results/*.json*"), *ROOT.glob("deploy/definitions/*.json"), *ROOT.glob("powerbi/**/*.*")]:
    if not f.is_file(): continue
    t = o = f.read_text(encoding="utf-8")
    for k in sorted(sub, key=len, reverse=True): t = re.sub(re.escape(k), sub[k], t, flags=re.I)
    for p, r in PAT: t = p.sub(r, t)
    if t != o: f.write_text(t, encoding="utf-8"); print("sanitized", f.relative_to(ROOT))
