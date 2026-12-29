"""Independent verification engine. Deterministic: no language model takes part in a decision."""
import re
from .models import Contract, Observation, Request, Status, Verdict

PASS, FAIL, NA = "PASS", "FAIL", "NOT CHECKED"


def verify(req: Request, obs: list[Observation], reference: dict | None, current_release: str, contract: Contract | None = None) -> Verdict:
    """Compare engine observations with each other and with the reference cell.

    Never votes and never substitutes: any disagreement yields INCONSISTENT.
    """
    c = contract or Contract()
    ck = dict.fromkeys(("authorization", "semantics", "period", "snapshot", "arithmetic", "population", "churners", "reference", "cross_engine"), NA)
    why: list[str] = []

    def fail(k, msg):
        ck[k] = FAIL; why.append(msg)

    region = c.region(req.region) or req.region
    if region not in req.authorized_regions:
        return Verdict(status=Status.DENIED, checks={**ck, "authorization": FAIL}, reasons=["The caller is not authorized for the requested scope."])
    ck["authorization"] = PASS

    if (req.metric_id, req.metric_version) != (c.id, c.version) or (req.contract_hash and req.contract_hash != c.hash):
        fail("semantics", f"Definition {req.metric_id} v{req.metric_version} is not the approved contract {c.id} v{c.version}.")
    else:
        ck["semantics"] = PASS

    failed = [o for o in obs if o.error]
    live = [o for o in obs if not o.error and o.eligible is not None and o.churned is not None]
    for o in failed:
        why.append(f"{o.engine}: {o.error}")
    if not live:
        gone = any("version" in (o.error or "").lower() or "retention" in (o.error or "").lower() for o in failed)
        return Verdict(status=Status.NOT_REPRODUCIBLE if gone else Status.INSUFFICIENT, checks=ck, reasons=why or ["No engine returned a result."])

    def each(k, ok, msg):
        bad = [o for o in live if not ok(o)]
        ck[k] = FAIL if bad else PASS
        why.extend(msg(o) for o in bad)

    each("period", lambda o: o.quarter in (None, req.quarter), lambda o: f"{o.engine} used {o.quarter}, but the question resolves to {req.quarter}.")
    each("snapshot", lambda o: o.release_id == current_release, lambda o: f"{o.engine} read release {o.release_id}; the approved release is {current_release}.")
    each("arithmetic", lambda o: o.rate is None and not o.eligible or o.rate is not None and o.eligible and abs(o.rate - o.churned / o.eligible) <= 1e-9,
         lambda o: f"{o.engine} reported {o.rate} but {o.churned}/{o.eligible} does not equal it.")

    if reference:
        def cmp(k, count, dig, label):
            each(k, lambda o: getattr(o, count) == reference[count] and (getattr(o, dig) in (None, reference[dig])),
                 lambda o: f"{o.engine}: {label} {getattr(o, count):,} vs reference {reference[count]:,}" +
                           (" (same count, different customers)." if getattr(o, count) == reference[count] else f" (difference {getattr(o, count) - reference[count]:+,})."))
        cmp("population", "eligible", "eligible_digest", "eligible customers")
        cmp("churners", "churned", "churned_digest", "churned customers")
        ck["reference"] = PASS if ck["population"] == ck["churners"] == PASS else FAIL

    one = lambda k: len({getattr(o, k) for o in live if getattr(o, k)}) <= 1
    same = len({(o.eligible, o.churned) for o in live}) == 1 and one("churned_digest") and one("eligible_digest")
    lineages = {o.lineage for o in live}
    if not same:
        fail("cross_engine", "Engines disagree: " + "; ".join(f"{o.engine} {o.churned:,}/{o.eligible:,}" for o in live) + ".")
    elif len(lineages) >= 2:
        ck["cross_engine"] = PASS
    else:
        why.append("Engines agree but share one lineage, so agreement is not independent confirmation.")

    o = live[0]
    if FAIL in ck.values():
        return Verdict(status=Status.INCONSISTENT, checks=ck, reasons=why)
    val = dict(eligible=o.eligible, churned=o.churned, percent=None if o.rate is None else round(o.rate * 100, 6))
    # Equal counts can hide different customers, so VERIFIED also needs matching ID digests:
    # one engine against the reference, or two lineages against each other. An empty cohort has no members.
    listed = {o.lineage for o in live if o.eligible_digest and o.churned_digest}
    members = o.eligible == 0 or (ck["reference"] == PASS and bool(listed)) or (ck["cross_engine"] == PASS and len(listed) >= 2)
    if ck["reference"] == PASS or ck["cross_engine"] == PASS:
        if not members:
            why.append("Counts agree, but customer membership was not compared.")
        return Verdict(status=Status.VERIFIED if members and not failed else Status.PARTIAL, checks=ck, reasons=why, **val)
    return Verdict(status=Status.INSUFFICIENT, checks=ck, reasons=why)


# --- narrative ---------------------------------------------------------------------------------
CAUSAL = re.compile(r"\b(caus\w*|because|due to|driven by|drove|driver of|result(?:ed|s)? (?:of|from|in)|led to|leading to|attribut\w+|as a consequence|owing to|thanks to|explains? (?:the|why)|responsible for|contribut\w+|primarily from|stem\w* from|fuel\w+ by)\b", re.I)
HEDGE = re.compile(r"\b(association|associated|correlat\w*|not (?:been )?(?:establish\w*|prove\w*|confirm\w*|shown|demonstrat\w*)|cannot (?:be )?(?:establish\w*|prove\w*|determin\w*|confirm\w*|say|conclu\w*)|does not (?:prove|establish|imply|show)|do not (?:prove|establish|imply|show)|no evidence|unknown|not caus\w*|no caus\w*|not a cause)\b", re.I)
PCT = re.compile(r"(?<![\d.])(\d{1,3}(?:\.\d+)?)\s?(?:%|percent\b)(?!\s*(?:age)?\s*points?)", re.I)


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z*\-|#])|\n+", text) if s.strip()]


def causal_sentences(text):
    """Sentences that assert a cause without qualifying it. Lexical and conservative by design."""
    return [s for s in sentences(text) if CAUSAL.search(s) and not HEDGE.search(s)]


def unsupported_percentages(text, supported: list[float], tol=0.01):
    """Percentages in the text that no verified claim supports at its own displayed precision."""
    bad = []
    for m in PCT.finditer(text):
        v = float(m.group(1)); dec = len(m.group(1).split(".")[1]) if "." in m.group(1) else 0
        if not any(abs(v - round(s, dec)) <= (tol if dec >= 2 else 1e-9) for s in supported):
            bad.append(m.group(0))
    return bad
