"""Evidence records: canonicalise, hash, sign, verify, link."""
import base64, os, uuid
from datetime import datetime, timezone
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from .models import ROOT, Contract, Observation, Request, Verdict, canonical, sha

KEY = Path(os.environ.get("PCA_SIGNING_KEY", Path.home() / ".pca" / "signing_key.pem"))
PUB = ROOT / "contracts/trusted_signer.pub.pem"


class LocalSigner:
    """Lab signer. The private key stays outside the repository; only the public key is published."""
    alg = "ES256"

    def __init__(self, key=KEY, pub=PUB):
        if not key.exists():
            key.parent.mkdir(parents=True, exist_ok=True)
            k = ec.generate_private_key(ec.SECP256R1())
            key.write_bytes(k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
            pub.write_bytes(k.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
        self.k = serialization.load_pem_private_key(key.read_bytes(), None)

    def sign(self, data: bytes) -> str:
        return base64.b64encode(self.k.sign(data, ec.ECDSA(hashes.SHA256()))).decode()


class KeyVaultSigner:
    """Production option (not exercised in this lab: tenant policy blocks public vault access)."""
    alg = "ES256"

    def __init__(self, key_id):
        from azure.identity import DefaultAzureCredential
        from azure.keyvault.keys.crypto import CryptographyClient
        self.c = CryptographyClient(key_id, DefaultAzureCredential())

    def sign(self, data: bytes) -> str:
        from azure.keyvault.keys.crypto import SignatureAlgorithm
        from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
        h = hashes.Hash(hashes.SHA256()); h.update(data)
        s = self.c.sign(SignatureAlgorithm.es256, h.finalize()).signature
        return base64.b64encode(encode_dss_signature(int.from_bytes(s[:32], "big"), int.from_bytes(s[32:], "big"))).decode()


def build(req: Request, obs: list[Observation], v: Verdict, release: dict, reference_hash: str, signer, supersedes=None, claim_type="rate") -> dict:
    c = Contract()
    body = {
        "schema_version": "1.0", "verification_id": "PCA-" + uuid.uuid4().hex[:12].upper(), "issued_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "claim_type": claim_type, "question": req.question,
        "metric": {"id": req.metric_id, "version": req.metric_version, "contract_sha256": c.hash},
        "filters": {"region": c.region(req.region) or req.region, "quarter": req.quarter},
        "data_context": release, "identity": {"persona": req.persona, "authorized_regions": sorted(req.authorized_regions)},
        "executions": [o.model_dump(exclude_none=True) for o in obs], "reference_sha256": reference_hash,
        "result": {"eligible": v.eligible, "churned": v.churned, "percent": v.percent}, "checks": v.checks, "reasons": v.reasons, "status": v.status.value, "supersedes": supersedes}
    if v.status.value == "ACCESS DENIED":
        body["executions"], body["result"], body["reference_sha256"] = [], None, None
    return {"body": body, "integrity": {"body_sha256": sha(body), "alg": signer.alg, "signature": signer.sign(canonical(body))}}


def check_integrity(rec: dict, pub=PUB) -> bool:
    k = serialization.load_pem_public_key(pub.read_bytes())
    try:
        k.verify(base64.b64decode(rec["integrity"]["signature"]), canonical(rec["body"]), ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        return False
    return sha(rec["body"]) == rec["integrity"]["body_sha256"]
