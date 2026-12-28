"""Independent reference calculator.

Written from the prose of the metric contract, not from the SQL or DAX. It never
reads fact_churn, the governed snapshot, or any platform result. Each customer's
subscription history is replayed as an event sweep: +1 on start, -1 on end.
"""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
import hashlib


@dataclass
class Cell:
    eligible: set = field(default_factory=set)
    churned: set = field(default_factory=set)

    @property
    def rate(self):
        return len(self.churned) / len(self.eligible) if self.eligible else None

    def summary(self):
        return {"eligible": len(self.eligible), "churned": len(self.churned), "rate": self.rate,
                "eligible_digest": digest(self.eligible), "churned_digest": digest(self.churned)}


def digest(ids):
    return hashlib.sha256(",".join(map(str, sorted(ids))).encode()).hexdigest()


def replay(subs, start: datetime, end: datetime):
    """Return (eligible, first_total_loss_time) for one customer and one quarter.

    Convention: an instant T belongs to the period it opens. A subscription ending
    exactly at the quarter start is still in the opening cohort, and its loss falls
    in the quarter that starts at T. Simultaneous end+start is a renewal, not a loss.
    """
    opening = sum(1 for s, e in subs if s < start and (e is None or e >= start))
    if not opening:
        return False, None
    delta = defaultdict(int)
    for s, e in subs:
        if start <= s < end:
            delta[s] += 1
        if e is not None and start <= e < end:
            delta[e] -= 1
    live = opening
    for t in sorted(delta):
        live += delta[t]
        if live == 0:
            return True, t
    return True, None


def region_at(history, t: datetime):
    for region, f, to in history:
        if f < t and (to is None or to >= t):
            return region
    return None


def calculate(subs_by_customer, regions_by_customer, quarters):
    """quarters: {id: (start, end)} -> {(region, quarter_id): Cell}"""
    out = defaultdict(Cell)
    for cid, subs in subs_by_customer.items():
        for qid, (a, b) in quarters.items():
            eligible, lost = replay(subs, a, b)
            if not eligible:
                continue
            cell = out[region_at(regions_by_customer.get(cid, []), a), qid]
            cell.eligible.add(cid)
            if lost is not None:
                cell.churned.add(cid)
    return out


def load_parquet(folder, subscriptions="fact_subscriptions"):
    import pandas as pd
    from pathlib import Path
    f = Path(folder)
    none = lambda x: None if pd.isna(x) else x.to_pydatetime()
    subs, regs = defaultdict(list), defaultdict(list)
    s = pd.read_parquet(f / f"{subscriptions}.parquet", columns=["customer_id", "start_ts", "end_ts"])
    for c, a, b in zip(s.customer_id, s.start_ts, s.end_ts):
        subs[c].append((a.to_pydatetime(), none(b)))
    r = pd.read_parquet(f / "customer_region_history.parquet")
    for c, n, a, b in zip(r.customer_id, r.region_name, r.valid_from, r.valid_to):
        regs[c].append((n, a.to_pydatetime(), none(b)))
    q = pd.read_parquet(f / "dim_quarter.parquet")
    qs = {i: (a.to_pydatetime(), b.to_pydatetime()) for i, a, b in zip(q.quarter_id, q.quarter_start_utc, q.next_quarter_start_utc)}
    return subs, regs, qs
