"""Twelve predefined failure modes plus one found during the build. One change at a time; every run is saved.

Mode "live" means a real query ran against Databricks or Fabric with the fault present.
Mode "record" means the fault was injected into a copy of a real evidence record or answer text.
"""
import copy, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src"))
from pca import engines as E
from pca.evidence import LocalSigner, build, check_integrity
from pca.models import Observation, Request, Status
from pca.platforms import CFG, PlatformError, dax, dbsql
from pca.verifier import causal_sentences, unsupported_percentages, verify

RAW, GOV = E.RAW, E.GOV
rel = E.current_release(); REF, RH = E.reference(rel["release_id"]); cell = REF["West|2026-Q3"]; REL = rel["release_id"]
req = Request(question="What was Western region churn in Q3 2026?", region="West", quarter="2026-Q3"); signer = LocalSigner(); rows = []
IN_Q = "region_at_event='West' AND event_ts >= TIMESTAMP '2026-07-01T00:00:00Z' AND event_ts < TIMESTAMP '2026-10-01T00:00:00Z'"
dig = "sha2(array_join(array_sort(collect_set({0})), ','), 256)"


def one(sql): return dbsql(sql)["rows"][0]
def ob(engine, n, d, lineage="faulty", **k): return Observation(engine=engine, lineage=lineage, eligible=int(d), churned=int(n), rate=int(n) / int(d), release_id=k.pop("release_id", REL), quarter=k.pop("quarter", "2026-Q3"), **k)
def add(i, name, mode, change, expected, status, reasons, ok, **extra):
    rows.append({"id": i, "name": name, "mode": mode, "change": change, "expected": expected, "actual": status, "reasons": reasons[:3], "detected": bool(ok), **extra}); print(i, name, "->", status, "OK" if ok else "MISSED", reasons[:2])


clean = [f("West", "2026-Q3") for f in E.ENGINES.values()]; v0 = verify(req, clean, cell, REL); rec0 = build(req, clean, v0, rel, RH, signer)
add("00", "Clean control", "live", "none", "VERIFIED", v0.status.value, v0.reasons, v0.status == Status.VERIFIED)

d = one(f"SELECT count(DISTINCT s.customer_id) d FROM {RAW}.fact_subscriptions s JOIN {RAW}.customer_region_history h ON h.customer_id=s.customer_id AND h.region_name='West' AND h.valid_from < TIMESTAMP '2026-10-01T00:00:00Z' AND (h.valid_to IS NULL OR h.valid_to >= TIMESTAMP '2026-10-01T00:00:00Z') WHERE s.start_ts < TIMESTAMP '2026-10-01T00:00:00Z' AND (s.end_ts IS NULL OR s.end_ts >= TIMESTAMP '2026-10-01T00:00:00Z')")["d"]
v = verify(req, [ob("databricks_sql", 4200, d)], cell, REL); add("01", "Wrong denominator", "live", f"closing population {int(d):,} instead of opening cohort", "INCONSISTENT", v.status.value, v.reasons, v.checks["population"] == "FAIL", observed_percent=round(420000 / int(d), 4))

n = one(f"SELECT count(*) n FROM {RAW}.fact_churn WHERE {IN_Q}")["n"]
v = verify(req, [ob("databricks_sql", n, 100000)], cell, REL); add("02", "Duplicate events", "live", f"count(*) over the event stream = {int(n):,}", "INCONSISTENT", v.status.value, v.reasons, v.checks["churners"] == "FAIL", observed_percent=int(n) / 1000)

o = E.power_bi("West", "2026-Q3", "model_stale"); v = verify(req, [clean[0], o], cell, REL)
add("03", "Stale Power BI model", "live", f"model bound to a frozen {o.release_id} copy", "INCONSISTENT", v.status.value, v.reasons, v.checks["snapshot"] == "FAIL", observed_percent=round(o.rate * 100, 4))

p = json.loads((ROOT / "results/persona_runs.json").read_text()); w = p["west_only"]["all_regions_2026Q3"]; a = p["multi_region"]["all_regions_2026Q3"]
tot = {"eligible": sum(REF[f"{r}|2026-Q3"]["eligible"] for r in ("West", "East", "Central", "South")), "churned": sum(REF[f"{r}|2026-Q3"]["churned"] for r in ("West", "East", "Central", "South")), "eligible_digest": None, "churned_digest": None}
v = verify(req, [ob("multi_region identity", a["churned"], a["eligible"], "governed_snapshot"), ob("west_only identity", w["churned"], w["eligible"], "governed_snapshot")], tot, REL)
add("04", "Different permissions", "live", "same SQL run by two identities", "INCONSISTENT", v.status.value, v.reasons, v.checks["population"] == "FAIL")

x = E.databricks("West", "2026-Q1"); v = verify(req, [x], cell, REL)
add("05", "Wrong quarter", "live", "agent used fiscal Q3 (January to March 2026)", "INCONSISTENT", v.status.value, v.reasons, v.checks["period"] == "FAIL", observed_percent=round(x.rate * 100, 4))

v = verify(req.model_copy(update={"metric_version": "1.1"}), clean, cell, REL); add("06", "Metric change", "record", "request cites unapproved version 1.1", "INCONSISTENT", v.status.value, v.reasons, v.checks["semantics"] == "FAIL")

bad = unsupported_percentages("Western churn was 4.60% in Q3 2026, based on 4,200 of 100,000 customers.", [4.2, 3.8]); y = clean[0].model_copy(update={"rate": .046}); v = verify(req, [y], cell, REL)
add("07", "Incorrect percentage", "record", "text and rate say 4.60%, counts say 4.20%", "INCONSISTENT", v.status.value, v.reasons + [f"unsupported text: {bad}"], v.checks["arithmetic"] == "FAIL" and bad)

r0 = one(f"SELECT count(*) d, sum(is_churned) n, {dig.format('customer_id')} de, sha2(array_join(array_sort(collect_set(CASE WHEN is_churned = 1 THEN customer_id END)), ','), 256) dc FROM {GOV}.customer_quarter_snapshot VERSION AS OF 0 WHERE region_at_start='West' AND quarter_id='2026-Q3'"); old = ob("databricks_sql", r0["n"], r0["d"], "governed_snapshot", release_id="2026-Q3-R0", eligible_digest=r0["de"], churned_digest=r0["dc"])
c0 = E.reference("2026-Q3-R0")[0]["West|2026-Q3"]; vo = verify(req, [old], c0, "2026-Q3-R0"); e0 = build(req, [old], vo, {"release_id": "2026-Q3-R0", "snapshot_version": "0"}, E.reference("2026-Q3-R0")[1], signer)
v = verify(req, [old], cell, REL); rev = build(req, clean, v0, rel, RH, signer, supersedes=e0["body"]["verification_id"])
add("08", "Late arrival", "live", f"R0 replayed with Delta time travel gives {int(r0['n']):,}; R1 gives 4,200", "R0 rejected as current; revision linked", v.status.value, v.reasons + [f"{rev['body']['verification_id']} supersedes {e0['body']['verification_id']}"], v.checks["snapshot"] == "FAIL" and vo.status == Status.VERIFIED and rev["body"]["supersedes"])

t = "Western churn was 4.20% in Q3 2026. The increase was caused by 18% more network incidents."; cs = causal_sentences(t)
add("09", "Unsupported cause", "record", "causal sentence added to a correct answer", "PARTIALLY VERIFIED, sentence removed", "PARTIALLY VERIFIED" if cs and not unsupported_percentages(t.replace(cs[0], ""), [4.2]) else "MISSED", [f"removed: {cs}"], cs == [t.split(". ", 1)[1]])

z = copy.deepcopy(rec0); z["body"]["result"]["churned"] = 3900; z["body"]["result"]["percent"] = 3.9
add("10", "Altered evidence", "record", "churned changed from 4,200 to 3,900 after signing", "signature rejected", "REJECTED" if not check_integrity(z) else "ACCEPTED", ["original record validates: " + str(check_integrity(rec0))], check_integrity(rec0) and not check_integrity(z))

try: dbsql(f"SELECT count(*) FROM {GOV}.customer_quarter_snapshot VERSION AS OF 9999"); err = None
except PlatformError as ex: err = str(ex)[:220]
v = verify(req, [Observation(engine="databricks_sql", lineage="governed_snapshot", quarter="2026-Q3", error=err)], cell, REL)
add("11", "Expired snapshot", "live", "replay asks for a Delta version that is not available", "NOT REPRODUCIBLE", v.status.value, v.reasons, v.status == Status.NOT_REPRODUCIBLE)

n1 = one(f"SELECT count(DISTINCT customer_id) n FROM {RAW}.fact_churn WHERE {IN_Q}")["n"]
n2 = dax("""EVALUATE ROW("n",CALCULATE([Lost Customers],Customer[Region]="West",'Churn Events'[Event Time]>=DATE(2026,7,1),'Churn Events'[Event Time]<DATE(2026,10,1)))""", CFG["model_legacy"])["rows"][0]["n"]
pair = [ob("databricks_sql", n1, 100000, "wrong_rule_sql"), ob("power_bi_dax", n2, 100000, "wrong_rule_dax")]
no = verify(req, pair, None, REL); v = verify(req, pair, cell, REL)
add("12", "Shared logic error", "live", f"SQL and DAX both skip the opening-cohort rule and agree on {int(n1):,}", "INCONSISTENT", v.status.value, v.reasons, v.status == Status.INCONSISTENT and int(n1) == int(n2), observed_percent=int(n1) / 1000, without_reference=no.status.value)

g = one(f"SELECT count(DISTINCT e.customer_id) n, {dig.format('e.customer_id')} dg FROM (SELECT * FROM {RAW}.fact_churn WHERE {IN_Q}) e JOIN {GOV}.customer_quarter_snapshot c ON c.customer_id=e.customer_id AND c.quarter_id='2026-Q3'")
naive = verify(req, [ob("databricks_sql", g["n"], 100000)], {**cell, "churned_digest": None, "eligible_digest": None}, REL)
v = verify(req, [ob("databricks_sql", g["n"], 100000, churned_digest=g["dg"])], cell, REL)
add("13", "Right rate, wrong customers", "live", f"region taken at the churn event: {int(g['n']):,} churners, 40 of them wrong", "INCONSISTENT", v.status.value, v.reasons, v.status == Status.INCONSISTENT, observed_percent=int(g["n"]) / 1000, counts_only_check=naive.status.value)

(ROOT / "results/failure_modes.json").write_text(json.dumps(rows, indent=1))
(ROOT / "results/evidence_sample.json").write_text(json.dumps(rec0, indent=2)); (ROOT / "results/evidence_r0.json").write_text(json.dumps(e0, indent=2)); (ROOT / "results/evidence_revision.json").write_text(json.dumps(rev, indent=2))
print(sum(r["detected"] for r in rows[1:]), "of", len(rows) - 1, "detected")
