"""Cover banner and 3-act architecture diagram, in the visual style of the Databricks-Blogs series."""
import base64
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[2]; D = ROOT / "docs/diagrams"
uri = lambda n: "data:image/svg+xml;base64," + base64.b64encode((ROOT / f"docs/icons/{n}.svg").read_bytes()).decode()
esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;")
img = lambda n, x, y, s: f'<image href="{uri(n)}" x="{x}" y="{y}" width="{s}" height="{s}"/>'

# --- cover -------------------------------------------------------------------------------------
o = [(D / "_series_banner_shell.svg.txt").read_text(encoding="utf-8-sig")]
o.append("""<text x="96" y="174" class="f h1">Proof-Carrying <tspan class="h1-accent">Analytics</tspan></text>
<text x="96" y="230" class="f subtitle">Verifiable and Consistent AI Answers Across Azure Databricks and Microsoft Fabric</text>""")
x = 96
for n, (t, c, w) in enumerate((("1/3  Define the Metric", "#FF3621", 226), ("2/3  Execute Everywhere", "#2DD4BF", 246), ("3/3  Verify the Answer", "#818CF8", 230))):
    o.append(f'<rect x="{x}" y="266" width="{w}" height="38" rx="19" fill="#0F172A" fill-opacity=".88" stroke="{c}" stroke-width="1.5" stroke-opacity=".85"/><circle cx="{x+22}" cy="285" r="5" fill="{c}"/><text x="{x+36}" y="290" class="f badge-txt" xml:space="preserve">{t}</text>')
    x += w
    if n < 2: o.append(f'<text x="{x+15}" y="290" class="f badge-txt">&#8594;</text>'); x += 38
o.append('<line x1="96" y1="344" x2="1504" y2="344" stroke="#334155" stroke-opacity=".6"/>')
CARDS = [("databricks", "Databricks Genie", "AI AGENT", "4.50%", "#FF3621", "#FF7A6B"), ("data-agent", "Fabric Data Agent", "AI AGENT", "3.90%", "#14B8A6", "#5EEAD4"), ("power-bi", "Power BI", "SEMANTIC MODEL", "4.66%", "#EAB308", "#FDE047"), ("azure-openai", "Custom AI Agent", "AZURE OPENAI", "3.58%", "#0EA5E9", "#7DD3FC")]
for i, (ic, nm, role, before, c, lc) in enumerate(CARDS):
    o.append(f'''<g transform="translate({96+296*i},396)" filter="url(#cardShadow)"><rect width="224" height="386" rx="20" fill="url(#cardGlass)" stroke="{c}" stroke-width="1.8" stroke-opacity=".8"/><rect width="224" height="6" rx="3" fill="{c}"/>
<rect x="56" y="36" width="112" height="112" rx="26" fill="url(#iconWell)"/>{img(ic, 76, 56, 72)}
<text x="112" y="188" text-anchor="middle" class="f card-name">{nm}</text><text x="112" y="213" text-anchor="middle" class="f card-role">{role}</text><line x1="28" y1="236" x2="196" y2="236" stroke="#334155"/>
<text x="28" y="272" class="f card-tag">Before</text><text x="196" y="273" text-anchor="end" class="f" style="font-size:21px;font-weight:700;fill:#94A3B8">{before}</text><line x1="{196-64}" y1="266" x2="198" y2="266" stroke="#FF3621" stroke-width="2.4"/>
<text x="28" y="330" class="f card-tag">After</text><text x="196" y="333" text-anchor="end" class="f" style="font-size:29px;font-weight:700;fill:#F8FAFC">4.20%</text></g>''')
o.append('''<g transform="translate(1280,396)" filter="url(#cardShadow)"><rect width="224" height="386" rx="20" fill="url(#cardGlass)" stroke="#22C55E" stroke-width="2.4"/><rect width="224" height="6" rx="3" fill="#22C55E"/>
<circle cx="112" cy="92" r="50" fill="#22C55E" fill-opacity=".16" stroke="#22C55E" stroke-width="3"/><path d="M88 93 L105 110 L138 75" fill="none" stroke="#4ADE80" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>
<text x="112" y="188" text-anchor="middle" class="f" style="font-size:34px;font-weight:700;fill:#F8FAFC">4.20%</text><text x="112" y="213" text-anchor="middle" class="f card-role" style="fill:#4ADE80">VERIFIED</text><line x1="28" y1="236" x2="196" y2="236" stroke="#334155"/>
<text x="112" y="272" text-anchor="middle" class="f card-tag">4,200 of 100,000 customers</text><text x="112" y="302" text-anchor="middle" class="f card-tag">Independent recalculation</text><text x="112" y="332" text-anchor="middle" class="f card-tag">Signed evidence record</text></g>
<line x1="1216" y1="589" x2="1268" y2="589" stroke="#4ADE80" stroke-width="3" marker-end="url(#g)"/><defs><marker id="g" viewBox="0 0 12 12" refX="9" refY="6" markerWidth="6.5" markerHeight="6.5"><path d="M1 1.5 L10 6 L1 10.5 z" fill="#4ADE80"/></marker></defs>
<text x="800" y="844" text-anchor="middle" class="f" style="font-size:16px;font-weight:500;fill:#94A3B8">One question. Multiple AI agents. One governed business definition. One independently verified answer.</text></svg>''')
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
card(884, 716, 340, 194, "#107C10", None, "Signed Evidence Record", "Publish, qualify or withhold", ["Question, contract, versions, queries", "SHA-256 digest, ES256 signature", "Replayable while data is retained"], "4.20% VERIFIED • Cause: not established")
link(401, 816, 64, "Compare", "#3730C4", "v"); link(815, 816, 64, "Sign", "#0078D4", "b")
a.append('<rect x="36" y="942" width="1208" height="44" rx="6" fill="#F3F2F1" stroke="#E1DFDD"/>' + img("entra-managed-identity", 50, 952, 24) + f'<text x="86" y="969" font-size="13" fill="#323130"><tspan font-weight="600">Governance plane:</tspan> Microsoft Entra ID • Unity Catalog privileges • Fabric workspace roles • The controlled endpoint checks permission before any query</text></svg>')
(D / "3-act-architecture-diagram.svg").write_text("\n".join(a), encoding="utf-8")
with sync_playwright() as p:
    b = p.chromium.launch()
    for n, w, h in (("blog-cover-banner", 1600, 900), ("3-act-architecture-diagram", 1280, 1010)):
        g = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=1.5); g.goto((D / f"{n}.svg").as_uri()); g.screenshot(path=str(D / f"{n}.png")); print(n)
    b.close()

