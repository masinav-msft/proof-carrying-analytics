"""Contract, claim and evidence models."""
import hashlib, json, re
from enum import Enum
from pathlib import Path
from typing import Optional
import yaml
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[2]


class Status(str, Enum):
    VERIFIED = "VERIFIED"
    PARTIAL = "PARTIALLY VERIFIED"
    INCONSISTENT = "INCONSISTENT"
    INSUFFICIENT = "INSUFFICIENT EVIDENCE"
    NOT_REPRODUCIBLE = "NOT REPRODUCIBLE"
    DENIED = "ACCESS DENIED"


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, default=str).encode()


def sha(obj) -> str:
    return hashlib.sha256(obj.encode() if isinstance(obj, str) else canonical(obj)).hexdigest()


class Contract:
    def __init__(self, path=ROOT / "contracts/customer_churn_rate.v1.0.yaml"):
        self.doc = yaml.safe_load(Path(path).read_text(encoding="utf-8-sig"))
        self.id, self.version, self.hash = self.doc["id"], self.doc["version"], sha(self.doc)
        self.alias = {a: r for r, xs in self.doc["region"]["aliases"].items() for a in xs}

    def region(self, text: str) -> Optional[str]:
        return self.alias.get((text or "").strip().lower())

    @staticmethod
    def quarter(text: str) -> Optional[str]:
        m = re.fullmatch(r"(20\d\d)-Q([1-4])", (text or "").strip().upper())
        return m.group(0) if m else None

    def lineage(self, engine):
        return self.doc["implementations"][engine]["lineage"]


class Request(BaseModel):
    question: str
    region: str
    quarter: str
    metric_id: str = "CUSTOMER_CHURN_RATE"
    metric_version: str = "1.0"
    contract_hash: Optional[str] = None
    persona: str = "multi_region_analyst"
    authorized_regions: list[str] = Field(default_factory=lambda: ["West", "East", "Central", "South"])


class Observation(BaseModel):
    """What one engine actually returned."""
    engine: str
    lineage: str
    eligible: Optional[int] = None
    churned: Optional[int] = None
    rate: Optional[float] = None
    churned_digest: Optional[str] = None
    eligible_digest: Optional[str] = None
    release_id: Optional[str] = None
    quarter: Optional[str] = None
    query_hash: Optional[str] = None
    execution_ref: Optional[str] = None
    ms: Optional[int] = None
    error: Optional[str] = None


class Verdict(BaseModel):
    status: Status
    checks: dict[str, str]
    reasons: list[str]
    eligible: Optional[int] = None
    churned: Optional[int] = None
    percent: Optional[float] = None
