"""Cover banner and 3-act architecture diagram."""
import base64
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[2]; D = ROOT / "docs/diagrams"
uri = lambda n: "data:image/svg+xml;base64," + base64.b64encode((ROOT / f"docs/icons/{n}.svg").read_bytes()).decode()
esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;")
img = lambda n, x, y, s: f'<image href="{uri(n)}" x="{x}" y="{y}" width="{s}" height="{s}"/>'

# --- cover -------------------------------------------------------------------------------------
C = lambda x, y, t, sz, w=400, c="#242424", a="start": f'<text x="{x}" y="{y}" font-size="{sz}" font-weight="{w}" fill="{c}" text-anchor="{a}">{esc(t)}</text>'
o = ["""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 900" width="1600" height="900" font-family="'Segoe UI',sans-serif" role="img" aria-label="Proof-Carrying Analytics: verifiable and consistent AI answers across Azure Databricks and Microsoft Fabric. Define, execute, verify.">
<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="#EAF3FB"/></linearGradient>
<filter id="sh" x="-5%" y="-5%" width="110%" height="116%"><feDropShadow dx="0" dy="3" stdDeviation="6" flood-color="#0B3A5E" flood-opacity=".10"/></filter>
<marker id="ar" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0L10 5L0 10z" fill="#0078D4"/></marker></defs>
<rect width="1600" height="900" fill="url(#bg)"/><rect width="1600" height="8" fill="#0078D4"/>"""]
o += [C(96, 158, "Proof-Carrying Analytics", 74, 700, "#0B2A42"), C(98, 214, "Verifiable and consistent AI answers across Azure Databricks and Microsoft Fabric", 30, 400, "#42566A")]
COLS = [(96, 416, "Define", "One governed business definition", "#C43E1C"), (582, 436, "Execute", "Every agent uses the same metric", "#0F6CBD"), (1088, 416, "Verify", "An independent check before publishing", "#107C41")]
for x, w, h, sub, c in COLS:
    o.append(f'<rect x="{x}" y="290" width="{w}" height="440" rx="14" fill="#fff" stroke="#D5E0EA" filter="url(#sh)"/>' + C(x + 32, 350, h, 36, 700, c) + C(x + 32, 385, sub, 19.5, 400, "#42566A") + f'<line x1="{x+32}" y1="412" x2="{x+w-32}" y2="412" stroke="#E3EAF1"/>')
for x in (520, 1026): o.append(f'<line x1="{x}" y1="510" x2="{x+50}" y2="510" stroke="#0078D4" stroke-width="4" marker-end="url(#ar)"/>')
for k, (ic, t, u) in enumerate((("databricks", "Azure Databricks", "Unity Catalog metric view"), ("fabric", "Microsoft Fabric", "Direct Lake semantic model"), ("onelake", "OneLake", "Shared data, no copy"))):
    y = 440 + 94 * k; o.append(img(ic, 128, y, 54) + C(204, y + 24, t, 22, 600) + C(204, y + 50, u, 18, 400, "#52667A"))
for k, (ic, t) in enumerate((("databricks", "Databricks Genie"), ("data-agent", "Fabric Data Agent"), ("power-bi", "Power BI"), ("azure-openai", "Custom AI agent"))):
    cx, y = 692 + 216 * (k % 2), 446 + 142 * (k // 2); o.append(img(ic, cx - 32, y, 64) + C(cx, y + 96, t, 19.5, 600, "#242424", "middle"))
for k, t in enumerate(("Recalculate independently", "Compare the actual records", "Keep signed evidence")):
    y = 462 + 60 * k; o.append(f'<circle cx="1134" cy="{y}" r="15" fill="#107C41"/><path d="M1127 {y} l5 6 l10 -12" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>' + C(1164, y + 7, t, 21, 600))
o.append('<rect x="1120" y="642" width="352" height="54" rx="8" fill="#EDF7F0"/>' + C(1296, 676, "Publish, qualify or withhold", 20, 600, "#0B5A2F", "middle"))
o.append(C(800, 812, "One question. Multiple AI agents. One governed definition. One independently verified answer.", 25, 600, "#0B2A42", "middle") + "</svg>")
(D / "blog-cover-banner.svg").write_text("\n".join(o), encoding="utf-8")

# --- architecture ------------------------------------------------------------------------------
T = lambda x, y, s, sz=13, w=400, c="#242424", a="start": f'<text x="{x}" y="{y}" font-size="{sz}" font-weight="{w}" fill="{c}" text-anchor="{a}">{esc(s)}</text>'
a = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 1010" width="1280" height="1010" font-family="\'Segoe UI\',sans-serif" role="img" aria-label="Proof-carrying analytics 3-act architecture"><defs><filter id="s" x="-5%" y="-5%" width="110%" height="115%"><feDropShadow dx="0" dy="1.5" stdDeviation="2" flood-opacity=".14"/></filter>',
     "".join(f'<marker id="{i}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{c}"/></marker>' for i, c in (("b", "#0078D4"), ("t", "#117865"), ("v", "#3730C4"), ("o", "#D83B01"))), "</defs>",
     '<rect width="1280" height="1010" fill="#fff"/><rect width="1280" height="6" fill="#0078D4"/>', T(36, 41, "Proof-Carrying Analytics: Verifiable and Consistent AI Answers Across Two Platforms", 20, 600), T(36, 63, "3-Act Blueprint (Define → Execute → Verify): Azure Databricks & Microsoft Fabric Better Together", 13, 400, "#605E5C"), '<line x1="36" y1="76" x2="1244" y2="76" stroke="#E1DFDD"/>']
def act(y, h, label, w, col, title, sub):
    a.append(f'<rect x="36" y="{y}" width="1208" height="{h}" rx="8" fill="#FAF9F8" stroke="#C8C6C4" stroke-dasharray="5 4"/><rect x="37" y="{y+1}" width="1206" height="36" rx="7" fill="#F3F2F1"/><rect x="48" y="{y+8}" width="{w}" height="22" rx="4" fill="{col}"/>' + T(48 + w / 2, y + 23.5, label, 12, 700, "#fff", "middle") + T(62 + w, y + 24, title, 15, 600) + T(1232, y + 24, sub, 12.5, 400, "#605E5C", "end"))
def card(x, y, w, h, col, ic, name, role, bullets, foot=None, icons=()):
    a.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#fff" stroke="#E1DFDD" filter="url(#s)"/><rect x="{x}" y="{y}" width="4" height="{h}" rx="2" fill="{col}"/>')
    tx = x + 18
    if ic: a.append(img(ic, x + 18, y + 15, 38)); tx = x + 68
    a.append(T(tx, y + 31, name, 14.5, 600) + T(tx, y + 50, role, 12.5, 600, col) + f'<line x1="{x+18}" y1="{y+66}" x2="{x+w-18}" y2="{y+66}" stroke="#EDEBE9"/>')
    for i, b in enumerate(bullets): a.append(T(x + 18, y + 88 + 20 * i, "• " + b, 12.5, 400, "#323130"))
    if foot:
        fy = y + h - 44; a.append(f'<rect x="{x+18}" y="{fy}" width="{w-36}" height="32" rx="4" fill="#FAF9F8" stroke="#EDEBE9"/>'); fx = x + 30
        if icons:
            for n, l in icons: a.append(img(n, fx, fy + 6, 20) + T(fx + 27, fy + 21, l, 12)); fx += 27 + 7.2 * len(l) + 16
        else: a.append(T(x + w / 2, fy + 21, foot, 12, 400, "#242424", "middle"))
def link(x, y, w, lab, col, m, both=False):
    a.append(f'<rect x="{x}" y="{y-28}" width="{w}" height="19" rx="3" fill="#fff" stroke="{col}"/>' + T(x + w / 2, y - 14.5, lab, 11, 400, "#242424", "middle") + f'<line x1="{x+2}" y1="{y}" x2="{x+w-2}" y2="{y}" stroke="{col}" stroke-width="2" marker-end="url(#{m})"' + (f' marker-start="url(#{m})"' if both else "") + "/>")
def down(y, lab, col, m): a.append(f'<line x1="640" y1="{y}" x2="640" y2="{y+46}" stroke="{col}" stroke-width="2" marker-end="url(#{m})"/><rect x="440" y="{y+9}" width="400" height="23" rx="4" fill="#fff" stroke="{col}"/>' + T(640, y + 25, lab, 12, 400, "#242424", "middle"))
act(90, 258, "ACT 1 : DEFINE (1/3)", 142, "#D83B01", "One Definition, Implemented on Both Platforms", "The contract is owned by the business, not by an engine")
card(56, 140, 340, 194, "#D83B01", None, "Shared Semantic Contract", "CUSTOMER_CHURN_RATE v1.0", ["Who counts: active at quarter start", "What counts: first loss of all subscriptions", "When and where: UTC quarter, opening region"], "Versioned • Approved • Hashed")
card(470, 140, 340, 194, "#FF3621", "databricks", "Azure Databricks", "Unity Catalog", ["Governed cohort table", "Metric view for SQL and Genie", "Data releases as Delta versions"], "x", [("storage", "Azure Data Lake Storage (Delta)")])
card(884, 140, 340, 194, "#117865", "fabric", "Microsoft Fabric & OneLake", "Mirrored Unity Catalog", ["Reads the same files, no copy", "Direct Lake semantic model (DAX)", "SQL analytics endpoint (T-SQL)"], "x", [("mirrored-catalog", "Mirrored catalog"), ("onelake", "OneLake")])
link(401, 240, 64, "Implement", "#D83B01", "o"); link(815, 240, 64, "Mirror", "#0078D4", "b")
down(348, "Same Definition, Same Data Release", "#117865", "t")
act(398, 218, "ACT 2 : EXECUTE (2/3)", 150, "#3730C4", "Every Interface Uses the Governed Metric", "The model explains the number. It never calculates it")
for i, (ic, n, r, c, b) in enumerate((("databricks", "Databricks Genie", "Conversational agent", "#D83B01", ["Governed metric view", "Signal evidence table"]), ("data-agent", "Fabric Data Agent", "Conversational agent", "#417505", ["Governed semantic model", "Short business instructions"]), ("power-bi", "Power BI", "Semantic model", "#8A6100", ["Approved DAX measure", "Reports its data release"]), ("azure-openai", "Custom AI Agent", "Controlled endpoint", "#0078D4", ["Fixed metric queries only", "Can withhold an answer"]))):
    card(56 + 298 * i, 448, 274, 150, c, ic, n, r, b)
down(616, "Counts, Rates, Customer-ID Digests, Release", "#3730C4", "v")
act(666, 258, "ACT 3 : VERIFY (3/3)", 140, "#0078D4", "Recalculate, Compare, Then Publish or Withhold", "Agreement between tools is not proof")
card(56, 716, 340, 194, "#3730C4", None, "Independent Calculation", "Two separate methods", ["Fabric T-SQL over the raw tables", "Python replay of raw event history", "Neither reads the governed cohort"], "x", [("fabric", "T-SQL"), ("onelake", "Raw tables")])
card(470, 716, 340, 194, "#0078D4", None, "Nine Deterministic Checks", "No AI model takes part in the decision", ["Permission, definition, period, release", "Arithmetic, customers, cross-engine", "Unsupported causes are removed"], "No voting • No substitution")
card(884, 716, 340, 194, "#107C10", None, "Signed Evidence Record", "Publish, qualify or withhold", ["Question, contract, versions, queries", "SHA-256 digest, ES256 signature", "Replayable while data is retained"], "Rate and cause judged separately")
link(401, 816, 64, "Compare", "#3730C4", "v"); link(815, 816, 64, "Sign", "#0078D4", "b")
a.append('<rect x="36" y="942" width="1208" height="44" rx="6" fill="#F3F2F1" stroke="#E1DFDD"/>' + img("entra-managed-identity", 50, 952, 24) + f'<text x="86" y="969" font-size="13" fill="#323130"><tspan font-weight="600">Governance plane:</tspan> Microsoft Entra ID • Unity Catalog privileges • Fabric workspace roles • The controlled endpoint checks permission before querying customer data</text></svg>')
(D / "3-act-architecture-diagram.svg").write_text("\n".join(a), encoding="utf-8")
with sync_playwright() as p:
    b = p.chromium.launch()
    for n, w, h in (("blog-cover-banner", 1600, 900), ("3-act-architecture-diagram", 1280, 1010)):
        g = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=1.5); g.goto((D / f"{n}.svg").as_uri()); g.screenshot(path=str(D / f"{n}.png")); print(n)
    b.close()

