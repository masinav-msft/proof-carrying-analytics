"""Deterministic generator for the fictional Contoso Telecom churn estate.

Everything is synthetic. The West region is constructed so that the contract
definition gives 3,800 / 100,000 in 2026-Q2 and 4,200 / 100,000 in 2026-Q3,
while common alternative definitions give different, explainable numbers.

    python data/generate.py --out data/out
"""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd

SEED = 20261001
REGIONS = ["West", "East", "Central", "South"]
RING = {"West": "South", "South": "Central", "Central": "East", "East": "West"}
PLANS = ["Prepaid Flex", "Standard", "Premium"]
FEE = {"Prepaid Flex": 35.0, "Standard": 60.0, "Premium": 95.0}
QUARTERS = ["2024-Q4", "2025-Q1", "2025-Q2", "2025-Q3", "2025-Q4", "2026-Q1", "2026-Q2", "2026-Q3"]
R0_CUTOFF = np.datetime64("2026-10-02T06:00:00", "s")
R1_CUTOFF = np.datetime64("2026-10-08T06:00:00", "s")
LATE = 100
MIDNIGHT_CLOSE = 25
NAT = np.datetime64("NaT", "s")


def qstart(q):
    y, n = q.split("-Q")
    return np.datetime64(f"{y}-{(int(n)-1)*3+1:02d}-01T00:00:00", "s")


STARTS = [qstart(q) for q in QUARTERS] + [np.datetime64("2026-10-01T00:00:00", "s")]


def targets(rng):
    """Opening population O[r][p][q] and churners C[r][p][q]."""
    O, C = {}, {}
    west_open = {6: (20000, 50000, 30000), 7: (22000, 48500, 29500), 8: (21052, 46700, 28800)}
    west_churn = {6: (1200, 1800, 800), 7: (1430, 1950, 820)}
    base = {"West": 100000, "East": 82000, "Central": 61000, "South": 73000}
    share = {"West": (.20, .50, .30), "East": (.22, .48, .30), "Central": (.26, .50, .24), "South": (.30, .47, .23)}
    rate = {"West": (.058, .035, .026), "East": (.052, .031, .022), "Central": (.055, .034, .025), "South": (.060, .037, .028)}
    for r in REGIONS:
        for i, p in enumerate(PLANS):
            for q in range(9):
                growth = 0.92 + 0.0133 * q
                O[r, p, q] = int(round(base[r] * share[r][i] * min(growth, 1.0 if r == "West" else 2)))
                if r == "West" and q in west_open:
                    O[r, p, q] = west_open[q][i]
            for q in range(8):
                C[r, p, q] = int(round(O[r, p, q] * rate[r][i] * rng.uniform(.93, 1.07)))
                if r == "West" and q in west_churn:
                    C[r, p, q] = west_churn[q][i]
    return O, C


def generate():
    rng = np.random.default_rng(SEED)
    O, C = targets(rng)
    MAXC, MAXS = 700_000, 1_000_000
    c_sig = np.full(MAXC, NAT, "datetime64[s]")
    s_cust = np.zeros(MAXS, "int64"); s_plan = np.zeros(MAXS, "int8"); s_line = np.zeros(MAXS, "int8")
    s_start = np.full(MAXS, NAT, "datetime64[s]"); s_end = np.full(MAXS, NAT, "datetime64[s]")
    prim = np.full(MAXC, -1, "int64"); sec = np.full(MAXC, -1, "int64")
    nc = ns = 0
    hist, churn, sub_events = [], [], []
    late_ids = np.array([], "int64")
    qc_open, qc_churn, qc_time = {}, {}, {}

    def new_customers(n, r, starts):
        nonlocal nc
        ids = np.arange(nc, nc + n); nc += n
        c_sig[ids] = starts
        hist.append(pd.DataFrame({"c": ids, "region": r, "f": starts}))
        return ids

    def add_subs(ids, p, starts, line=0):
        nonlocal ns
        k = np.arange(ns, ns + len(ids)); ns += len(ids)
        s_cust[k] = ids; s_plan[k] = PLANS.index(p); s_line[k] = line; s_start[k] = starts
        (prim if line == 0 else sec)[ids] = k
        return k

    def rt(a, b, n):
        """Random second-resolution times in the open interval (a+1h, b-1h)."""
        lo, hi = int(a.astype("int64")) + 3600, int(b.astype("int64")) - 3600
        return rng.integers(lo, hi, n).astype("datetime64[s]")

    def rt_after(t, b):
        lo = t.astype("int64") + 3600
        hi = np.maximum(int(b.astype("int64")) - 60, lo + 1)
        return (lo + (rng.random(len(t)) * (hi - lo)).astype("int64")).astype("datetime64[s]")

    def lose(ids, t, region, q):
        s_end[prim[ids]] = t; prim[ids] = -1
        m = sec[ids] >= 0
        if m.any():
            k = sec[ids[m]]; s_end[k] = t[m]; sec[ids[m]] = -1
        churn.append(pd.DataFrame({"c": ids, "t": t, "region": region, "q": q}))

    active = {}
    for r in REGIONS:
        for p in PLANS:
            n = O[r, p, 0]
            st = rt(np.datetime64("2021-01-01T00:00:00", "s"), STARTS[0], n)
            ids = new_customers(n, r, st); add_subs(ids, p, st)
            two = ids[rng.random(n) < .12]; add_subs(two, p, c_sig[two], 1)
            active[r, p] = ids

    for q in range(8):
        qs, qe = STARTS[q], STARTS[q + 1]
        moved = {(r, p): [] for r in REGIONS for p in PLANS}
        nxt = {}
        for r in REGIONS:
            for p in PLANS:
                pool = active[r, p]
                assert len(pool) == O[r, p, q], (r, p, q, len(pool), O[r, p, q])
                qc_open[r, p, q] = pool
                nch = C[r, p, q]
                perm = rng.permutation(pool)
                ch, sv = perm[:nch], perm[nch:]
                t = rt(qs, qe, nch)
                if p == "Standard":
                    t[:10] = qs
                kmv = {"Prepaid Flex": 12, "Standard": 20, "Premium": 8}[p]
                nret = int(round(nch * 120 / 4200)); ndbl = max(1, nret // 12)
                islate = r == "West" and q == 7 and p == "Standard"
                mv = ch[10:10 + kmv]; mv_t = t[10:10 + kmv]
                tm = rt(qs, qe, kmv); lo = np.minimum(tm, mv_t - np.timedelta64(1800, "s")); tm = np.maximum(lo, qs + np.timedelta64(60, "s"))
                hist.append(pd.DataFrame({"c": mv, "region": RING[r], "f": tm}))
                reg = np.array([r] * nch, object); reg[10:10 + kmv] = RING[r]
                ret = ch[60:60 + nret]; ret_t = t[60:60 + nret]
                if islate:
                    late_ids = ch[400:]; late_ids = late_ids[sec[late_ids] < 0][:LATE]
                    pos = np.isin(ch, late_ids); t[pos] = rt(np.datetime64("2026-09-20T00:00:00", "s"), qe, LATE)
                lose(ch, t, reg, q)
                qc_churn[r, p, q] = ch; qc_time[r, p, q] = t
                back = rt_after(ret_t, qe - np.timedelta64(7200, "s")); add_subs(ret, p, back)
                dbl = ret[:ndbl]; dt = rt_after(back[:ndbl] , qe)
                lose(dbl, np.minimum(dt, qe - np.timedelta64(30, "s")), r, q)
                ret = ret[ndbl:]
                nmv = min(130, len(sv) // 10)
                mvs, sv = sv[:nmv], sv[nmv:]
                hist.append(pd.DataFrame({"c": mvs, "region": RING[r], "f": rt(qs, qe, nmv)}))
                moved[RING[r], p].append(mvs)
                cand = sv[sec[sv] >= 0][: int(.009 * len(pool))]
                s_end[sec[cand]] = rt(qs, qe, len(cand)); sec[cand] = -1
                rn = sv[-int(.005 * len(pool)):]
                tr = rt(qs, qe, len(rn)); s_end[prim[rn]] = tr; add_subs(rn, p, tr)
                nxt[r, p] = [sv, ret]
        for r in REGIONS:
            for i, p in enumerate(PLANS):
                have = np.concatenate(nxt[r, p] + moved[r, p])
                need = O[r, p, q + 1] - len(have)
                assert need >= 0, (r, p, q, need)
                st = rt(qs, qe, need); ids = new_customers(need, r, st); add_subs(ids, p, st)
                two = ids[rng.random(need) < .12]; add_subs(two, p, c_sig[two], 1)
                active[r, p] = np.concatenate([have, ids])
                nx = 100 if r == "West" and q == 7 else max(5, int(O[r, p, q] * .002))
                st = rt(qs, qe - np.timedelta64(20, "D"), nx); ids = new_customers(nx, r, st); add_subs(ids, p, st)
                lose(ids, rt_after(st, qe), r, q)

    mid = active["West", "Standard"][:MIDNIGHT_CLOSE]
    lose(mid, np.full(len(mid), STARTS[8]), "West", 8)

    # customer ids are shuffled so nothing about the outcome leaks from the key
    remap = rng.permutation(nc) + 1_000_001
    subs = pd.DataFrame({"subscription_id": np.arange(ns) + 50_000_001, "customer_id": remap[s_cust[:ns]],
                         "plan_name": np.array(PLANS)[s_plan[:ns]], "line_type": np.array(["PRIMARY", "ADD_ON"])[s_line[:ns]],
                         "start_ts": s_start[:ns], "end_ts": s_end[:ns]})
    subs["monthly_fee_usd"] = subs.plan_name.map(FEE)

    ch = pd.concat(churn, ignore_index=True)
    ch["customer_id"] = remap[ch.c]
    ch["ingest_ts"] = ch.t + pd.to_timedelta(rng.integers(300, 72000, len(ch)), unit="s")
    is_late = ch.c.isin(late_ids) & (ch.q == 7)
    ch.loc[is_late, "ingest_ts"] = pd.Timestamp("2026-10-05") + pd.to_timedelta(rng.integers(0, 172800, is_late.sum()), unit="s")
    ch["reason_code"] = rng.choice(["PRICE", "COMPETITOR", "SERVICE", "MOVE", "UNKNOWN"], len(ch), p=[.2, .2, .15, .05, .4])
    ch = ch.sort_values("t").reset_index(drop=True)
    ch["churn_event_id"] = np.arange(len(ch)) + 90_000_001
    dup = ch[~(ch.c.isin(late_ids))].sample(frac=.02, random_state=SEED).copy()
    dup["ingest_ts"] = (dup.ingest_ts + pd.to_timedelta(rng.integers(60, 86400, len(dup)), unit="s")).clip(upper=pd.Timestamp("2026-10-02T05:00:00"))
    orphan = ch.sample(n=120, random_state=SEED + 1).copy()
    orphan["customer_id"] = None; orphan["churn_event_id"] = np.arange(120) + 99_000_001
    orphan = orphan[orphan.ingest_ts < pd.Timestamp(R0_CUTOFF)]
    fc = pd.concat([ch, dup, orphan], ignore_index=True).sort_values(["ingest_ts", "churn_event_id"])
    fact_churn = pd.DataFrame({"churn_event_id": fc.churn_event_id.astype("int64"), "customer_id": fc.customer_id.astype("Int64"),
                               "event_ts": fc.t, "ingest_ts": fc.ingest_ts, "region_at_event": fc.region, "reason_code": fc.reason_code})

    h = pd.concat(hist, ignore_index=True).sort_values(["c", "f"], kind="stable")
    h["t"] = h.groupby("c").f.shift(-1)
    region_history = pd.DataFrame({"customer_id": remap[h.c], "region_name": h.region, "valid_from": h.f, "valid_to": h.t})
    cur = h.drop_duplicates("c", keep="last")
    customer = pd.DataFrame({"customer_id": remap[cur.c], "signup_ts": c_sig[cur.c.to_numpy()], "current_region": cur.region,
                             "segment": rng.choice(["Consumer", "Small Business"], len(cur), p=[.86, .14])}).sort_values("customer_id")

    # operational signals -------------------------------------------------------
    inc_n = {"West": [180, 184, 190, 188, 195, 197, 200, 236]}; cmp_n = {"West": [4500, 4600, 4700, 4720, 4850, 4900, 5000, 5600]}
    pro_n = {"West": [7300, 7400, 7500, 7650, 7700, 7900, 8000, 9200]}
    scale = {"East": .8, "Central": .62, "South": .75}
    inc, cmp_, pro = [], [], []
    for r in REGIONS:
        for q in range(8):
            f = lambda d: d["West"][q] if r == "West" else int(d["West"][min(q, 6)] * scale[r] * rng.uniform(.96, 1.04))
            qs, qe = STARTS[q], STARTS[q + 1]
            pool = np.concatenate([qc_open[r, p, q] for p in PLANS])
            chs = np.concatenate([qc_churn[r, p, q] for p in PLANS]); cht = np.concatenate([qc_time[r, p, q] for p in PLANS])
            sv = np.setdiff1d(pool, chs)
            n = f(inc_n); inc.append(pd.DataFrame({"region_name": r, "start_ts": rt(qs, qe, n), "duration_min": rng.integers(5, 400, n), "severity": rng.choice(["SEV1", "SEV2", "SEV3"], n, p=[.1, .3, .6])}))
            n = f(cmp_n); who = rng.choice(pool, n, replace=True)          # independent of churn by construction
            cmp_.append(pd.DataFrame({"c": who, "complaint_ts": rt(qs, qe, n), "category": rng.choice(["BILLING", "NETWORK", "SERVICE", "OTHER"], n)}))
            n = f(pro_n); ok = np.flatnonzero(cht > qs + np.timedelta64(10, "D")); nx = int(len(chs) * 1.55 * n / len(pool))
            k = rng.choice(ok, nx, replace=False); tx = rt_after(np.full(nx, qs), qs + np.timedelta64(9, "D"))
            pro.append(pd.DataFrame({"c": np.concatenate([chs[k], rng.choice(sv, n - nx, replace=False)]), "expiry_ts": np.concatenate([tx, rt(qs, qe, n - nx)])}))
    inc = pd.concat(inc, ignore_index=True); inc.insert(0, "incident_id", np.arange(len(inc)) + 1)
    cmp_ = pd.concat(cmp_, ignore_index=True); cmp_["c"] = remap[cmp_.c]; cmp_ = cmp_.rename(columns={"c": "customer_id"}); cmp_.insert(0, "complaint_id", np.arange(len(cmp_)) + 1)
    pro = pd.concat(pro, ignore_index=True); pro["c"] = remap[pro.c]; pro = pro.rename(columns={"c": "customer_id"}); pro.insert(0, "promotion_id", np.arange(len(pro)) + 1)

    dq = pd.DataFrame({"quarter_id": QUARTERS, "quarter_start_utc": STARTS[:8], "next_quarter_start_utc": STARTS[1:],
                       "fiscal_quarter": [f"FY{int(q[2:4]) + (int(q[-1]) >= 3)}-Q{(int(q[-1]) + 1) % 4 + 1}" for q in QUARTERS]})
    alias = pd.DataFrame([("West", "West"), ("Western", "West"), ("Western region", "West"), ("East", "East"), ("Eastern", "East"),
                          ("Central", "Central"), ("Midwest", "Central"), ("South", "South"), ("Southern", "South")], columns=["alias", "region_name"])
    late = remap[late_ids]
    # Release R0: what the platform knew at the 2 October cutoff
    subs0 = subs.copy(); m = subs0.customer_id.isin(late) & (subs0.end_ts >= pd.Timestamp("2026-07-01")); subs0.loc[m, "end_ts"] = pd.NaT
    churn0 = fact_churn[fact_churn.ingest_ts < pd.Timestamp(R0_CUTOFF)]
    return {"dim_customer": customer, "dim_region_alias": alias, "dim_quarter": dq, "customer_region_history": region_history,
            "fact_subscriptions": subs, "fact_subscriptions_r0": subs0, "fact_churn": fact_churn, "fact_churn_r0": churn0,
            "fact_network_incidents": inc, "fact_customer_complaints": cmp_, "fact_promotion_expirations": pro}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="data/out"); a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    man = {"seed": SEED, "r0_cutoff_utc": str(R0_CUTOFF), "r1_cutoff_utc": str(R1_CUTOFF), "tables": {}}
    for n, df in generate().items():
        df = df.copy()
        for c in df.select_dtypes("datetime").columns:
            df[c] = df[c].dt.tz_localize("UTC").astype("datetime64[us, UTC]")
        df = df.reset_index(drop=True); df.to_parquet(out / f"{n}.parquet", index=False)
        man["tables"][n] = {"rows": len(df), "sha256": hashlib.sha256(pd.util.hash_pandas_object(df, index=False).to_numpy().tobytes()).hexdigest()}
        print(f"{n:32s}{len(df):>10,}")
    (Path(__file__).parent / "release_fingerprint.json").write_text(json.dumps(man, indent=2))


if __name__ == "__main__":
    main()


