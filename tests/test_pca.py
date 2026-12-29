import copy, json, os, sys
from datetime import datetime, timedelta
from pathlib import Path
import duckdb, pytest
from hypothesis import given, settings, strategies as st
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src"))
from pca.evidence import LocalSigner, build, check_integrity
from pca.models import Contract, Observation, Request, Status
from pca.reference import calculate, replay
from pca.verifier import causal_sentences, unsupported_percentages, verify

A, B = datetime(2026, 7, 1), datetime(2026, 10, 1)
CASES = json.loads((ROOT / "tests/hand_checked_histories.json").read_text(encoding="utf-8-sig"))
d = lambda s: None if s is None else datetime.fromisoformat(s)

# The cohort logic of sql/databricks/03_governed_metric.sql in portable form
GOVERNED = """
WITH eligible AS (SELECT DISTINCT customer_id FROM s WHERE start_ts < $a AND (end_ts IS NULL OR end_ts >= $a)),
total_loss AS (SELECT e.customer_id, e.end_ts loss_ts FROM s e WHERE e.end_ts IS NOT NULL AND NOT EXISTS (
  SELECT 1 FROM s WHERE s.customer_id = e.customer_id AND s.start_ts <= e.end_ts AND (s.end_ts IS NULL OR s.end_ts > e.end_ts)))
SELECT e.customer_id, bool_or(coalesce(l.loss_ts >= $a AND l.loss_ts < $b, false)) FROM eligible e LEFT JOIN total_loss l USING (customer_id) GROUP BY 1"""
# The cohort logic of sql/fabric/churn_independent.sql in portable form
ISLANDS = """
WITH o AS (SELECT *, max(coalesce(end_ts, TIMESTAMP '9999-12-31')) OVER (PARTITION BY customer_id ORDER BY start_ts, subscription_id ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) c FROM s),
i AS (SELECT *, sum(CASE WHEN c >= start_ts THEN 0 ELSE 1 END) OVER (PARTITION BY customer_id ORDER BY start_ts, subscription_id ROWS UNBOUNDED PRECEDING) g FROM o),
v AS (SELECT customer_id, min(start_ts) f, max(coalesce(end_ts, TIMESTAMP '9999-12-31')) t FROM i GROUP BY customer_id, g)
SELECT customer_id, bool_or(t < $b) FROM v WHERE f < $a AND t >= $a GROUP BY 1"""


def sql(q, histories):
    con = duckdb.connect(); con.execute("CREATE TABLE s(subscription_id INT, customer_id INT, start_ts TIMESTAMP, end_ts TIMESTAMP)")
    r = [(100 * c + i, c, a, b) for c, subs in enumerate(histories) for i, (a, b) in enumerate(subs)]
    if r: con.executemany("INSERT INTO s VALUES (?,?,?,?)", r)
    return dict(con.execute(q, {"a": A, "b": B}).fetchall())


@pytest.mark.parametrize("c", CASES, ids=[c["case"] for c in CASES])
def test_hand_checked_history(c):
    subs = [(d(a), d(b)) for a, b in c["subs"]]
    e, t = replay(subs, A, B); assert (e, t is not None) == (c["eligible"], c["churned"])
    for q in (GOVERNED, ISLANDS):
        got = sql(q, [subs]); assert (0 in got, got.get(0, False)) == (c["eligible"], c["churned"])


day = st.integers(-60, 150).map(lambda n: A + timedelta(days=n))
sub = st.tuples(day, st.one_of(st.none(), st.integers(1, 120))).map(lambda x: (x[0], None if x[1] is None else x[0] + timedelta(days=x[1])))
@settings(max_examples=250, deadline=None)
@given(st.lists(st.lists(sub, max_size=5), min_size=1, max_size=4))
def test_three_implementations_agree_on_random_histories(h):
    ref = {i: t is not None for i, s in enumerate(h) for e, t in [replay(s, A, B)] if e}
    assert sql(GOVERNED, h) == ref == sql(ISLANDS, h)


def test_region_is_taken_at_quarter_start():
    cells = calculate({1: [(datetime(2026, 1, 1), datetime(2026, 9, 1))]}, {1: [("West", datetime(2026, 1, 1), datetime(2026, 8, 1)), ("South", datetime(2026, 8, 1), None)]}, {"Q": (A, B)})
    assert cells["West", "Q"].churned == {1} and ("South", "Q") not in cells


REQ = Request(question="q", region="Western", quarter="2026-Q3")
REF = {"eligible": 100000, "churned": 4200, "eligible_digest": "e", "churned_digest": "c"}
def ob(n=4200, m=100000, lin="governed_snapshot", **k):
    k = {"eligible_digest": "e", "churned_digest": "c", **k}
    return Observation(engine=k.pop("engine", lin), lineage=lin, eligible=m, churned=n, rate=k.pop("rate", n / m if m else None), release_id=k.pop("release_id", "R1"), quarter=k.pop("quarter", "2026-Q3"), **k)
S = Status
@pytest.mark.parametrize("name,obs,ref,want", [
    ("clean", [ob(), ob(lin="raw")], REF, S.VERIFIED), ("wrong denominator", [ob(m=96552)], REF, S.INCONSISTENT), ("stale", [ob(4100, release_id="R0")], REF, S.INCONSISTENT),
    ("wrong quarter", [ob(quarter="2026-Q1")], REF, S.INCONSISTENT), ("bad arithmetic", [ob(rate=.046)], REF, S.INCONSISTENT), ("majority is not proof", [ob(4500), ob(4500, lin="b"), ob(lin="c")], REF, S.INCONSISTENT),
    ("shared error caught by reference", [ob(4500), ob(4500, lin="b")], REF, S.INCONSISTENT), ("one lineage, no reference", [ob(), ob()], None, S.INSUFFICIENT), ("same count, other customers", [ob(churned_digest="x")], REF, S.INCONSISTENT),
    ("version gone", [Observation(engine="x", lineage="x", error="DELTA_VERSION_NOT_FOUND")], REF, S.NOT_REPRODUCIBLE), ("nothing ran", [], REF, S.INSUFFICIENT),
    ("counts only, reference", [ob(eligible_digest=None, churned_digest=None)], REF, S.PARTIAL),
    ("counts only, two lineages", [ob(), ob(lin="raw", eligible_digest=None, churned_digest=None)], None, S.PARTIAL),
    ("two lineages, other customers", [ob(), ob(lin="raw", churned_digest="x")], None, S.INCONSISTENT), ("two lineages, same customers", [ob(), ob(lin="raw")], None, S.VERIFIED), ("one engine down", [ob(), Observation(engine="x", lineage="x", error="timeout")], REF, S.PARTIAL)], ids=lambda x: x if isinstance(x, str) else "")
def test_decisions(name, obs, ref, want): assert verify(REQ, obs, ref, "R1").status == want


def test_connection_failure_becomes_a_withheld_result(monkeypatch):
    from pca import engines
    def down(*a, **k): raise ConnectionError("server-name-that-must-not-leak")
    monkeypatch.setattr(engines, "tsql", down); monkeypatch.setitem(engines.CFG, "sql_endpoint_server", "x")
    o = engines.fabric_sql("West", "2026-Q3")
    assert "ConnectionError" in o.error and "leak" not in o.error and verify(REQ, [o], REF, "R1").status == S.INSUFFICIENT


def test_empty_cohort_is_undefined_not_zero():
    v = verify(REQ, [ob(0, 0, rate=None), ob(0, 0, lin="raw", rate=None)], None, "R1"); assert v.status == S.VERIFIED and v.percent is None


def test_denied_record_reveals_nothing(tmp_path):
    r = REQ.model_copy(update={"authorized_regions": ["East"]}); o = [ob()]; v = verify(r, o, REF, "R1"); rec = build(r, o, v, {"release_id": "R1"}, "h", LocalSigner(tmp_path / "k", tmp_path / "p"))
    assert v.status == S.DENIED and "4200" not in json.dumps(rec) and rec["body"]["result"] is None


def test_tampering_breaks_the_signature(tmp_path):
    o = [ob(), ob(lin="raw")]; rec = build(REQ, o, verify(REQ, o, REF, "R1"), {"release_id": "R1"}, "h", LocalSigner(tmp_path / "k", tmp_path / "p")); bad = copy.deepcopy(rec); bad["body"]["result"]["churned"] = 3900
    assert check_integrity(rec, tmp_path / "p") and not check_integrity(bad, tmp_path / "p")


@pytest.mark.parametrize("text,n", [("Churn rose because of network incidents.", 1), ("The increase was driven by promotion expirations.", 1), ("Promotion expiry is associated with higher churn, but the cause is not established.", 0), ("Churn was 4.20%.", 0)])
def test_causal_guard(text, n): assert len(causal_sentences(text)) == n


@pytest.mark.parametrize("text,bad", [("Churn was 4.20%.", []), ("Churn was 4.2 percent.", []), ("Churn was 4.50%.", ["4.50%"]), ("It rose 0.40 percentage points to 4.20%.", [])])
def test_number_guard(text, bad): assert unsupported_percentages(text, [4.2, 3.8]) == bad


def test_contract_region_aliases():
    c = Contract(); assert c.region("Western region") == c.region("WEST") == "West" and c.region("Atlantis") is None and c.quarter("Q3") is None
