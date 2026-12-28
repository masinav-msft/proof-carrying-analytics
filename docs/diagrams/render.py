"""Render the explanatory diagrams from HTML, with official product icons embedded unmodified."""
import base64, json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[2]; OUT = ROOT / "docs/diagrams"
def ico(n, s=34): return f'<img width="{s}" height="{s}" style="object-fit:contain" src="data:image/svg+xml;base64,{base64.b64encode((ROOT / f"docs/icons/{n}.svg").read_bytes()).decode()}">'
CSS = """<style>*{box-sizing:border-box}body{margin:0;background:#fff;font-family:'Segoe UI',sans-serif;color:#1f2933;font-size:15px;line-height:1.38}
#c{padding:30px 34px;display:inline-block}h1{font-size:23px;margin:0 0 4px}.sub{color:#616e7c;margin:0 0 20px}.row{display:flex;gap:16px}.card{border:1.5px solid #cbd2d9;border-radius:8px;padding:13px 15px;background:#fff;flex:1;display:flex;gap:12px;align-items:flex-start}
.card b{display:block;font-size:15.5px}.card span{color:#52606d;font-size:13.5px}.band{border:1.5px solid;border-radius:10px;padding:14px 16px 16px}.band>h2{font-size:16px;margin:0 0 10px}.dn{height:30px;display:flex;justify-content:center;align-items:center;color:#7b8794;font-size:13px;gap:8px}
.dn:before{content:"";width:0;height:0;border:6px solid transparent;border-top:9px solid #7b8794;margin-top:7px}.g{border-color:#1a7f5a}.r{border-color:#c8553d}code{font-family:Consolas,monospace;font-size:13px}</style>"""
def card(icon, t, s, cls=""): return f'<div class="card {cls}">{ico(icon) if icon else ""}<div><b>{t}</b><span>{s}</span></div></div>'

ARCH = f"""<div id=c style="width:1240px"><h1>Proof-carrying analytics across Azure Databricks and Microsoft Fabric</h1><p class=sub>One question, four interfaces, one contract, three independent calculations</p>
<div class=row>{card("databricks","Databricks Genie","Conversational agent over the metric view")}{card("data-agent","Fabric data agent","Conversational agent over the semantic model")}{card("power-bi","Power BI","DAX measure over Direct Lake")}{card("azure-openai","Custom AI agent","Azure OpenAI with contract tools only")}</div>
<div class=dn>every path binds to the same definition</div>
<div class=band style="border-color:#3b6fd4;background:#f4f7fe"><h2>1&ensp;Shared semantic contract &nbsp;<code>CUSTOMER_CHURN_RATE v1.0</code></h2><div class=row>{card("","Population","Active at quarter start, counted by customer")}{card("","Churn event","First loss of all subscriptions, counted once")}{card("","Time and region","UTC calendar quarter, region at quarter start")}{card("","Release and scope","Data release, authorized regions")}</div></div>
<div class=dn>bounded, read-only, parameterised queries</div>
<div class=band style="border-color:#0f8b8d;background:#f1f9f9"><h2>2&ensp;Deterministic execution</h2>
<div class=row><div style="flex:1.05;border:1.5px solid #cbd2d9;border-radius:8px;background:#fff;padding:13px 15px"><div style="display:flex;gap:10px;align-items:center;margin-bottom:10px">{ico("databricks-azure",30)}<b>Azure Databricks, Unity Catalog</b></div><div class=row style="gap:10px">{card("","Raw tables","<code>pca_lab</code>")}{card("","Governed cohort and metric view","<code>pca_gov</code>")}</div><div style="display:flex;gap:10px;align-items:center;margin-top:12px;color:#52606d;font-size:13.5px">{ico("storage",26)}Delta files stay in Azure Data Lake Storage</div></div>
<div style="align-self:center;text-align:center;width:128px;color:#52606d;font-size:13px">{ico("mirrored-catalog",44)}<br>Mirrored Unity Catalog<br>metadata only, no copy<div style="font-size:24px;color:#7b8794;line-height:1">&rarr;</div></div>
<div style="flex:1.25;border:1.5px solid #cbd2d9;border-radius:8px;background:#fff;padding:13px 15px"><div style="display:flex;gap:10px;align-items:center;margin-bottom:10px">{ico("fabric",30)}<b>Microsoft Fabric</b>{ico("onelake",26)}<span style="color:#52606d;font-size:13.5px">OneLake</span></div><div class=row style="gap:10px">{card("semantic-model","Direct Lake model","DAX over the governed cohort")}{card("fabric","SQL analytics endpoint","T-SQL over raw tables, written separately")}</div></div></div></div>
<div class=dn>counts, unrounded rates, customer-ID digests, release</div>
<div class=band style="border-color:#7a4fd0;background:#f8f5fe"><h2>3&ensp;Independent verification</h2><div class=row>{card("","Reference","Python replay of raw event history. Never sees SQL, DAX or agent output")}{card("","Nine checks","Authorization, semantics, period, snapshot, arithmetic, population, churners, reference, cross-engine")}{card("","Narrative guard","Every percentage must be supported. Causal claims are removed")}{card("","Signed evidence","Canonical JSON, SHA-256, ES256 signature")}</div></div>
<div class=dn></div><div class=row><div class="card g" style="background:#f0f8f4;justify-content:center;text-align:center"><div><b style="font-size:21px;color:#1a7f5a">4.20% &middot; VERIFIED</b><span>4,200 of 100,000. Cause: INSUFFICIENT EVIDENCE</span></div></div><div class="card r" style="background:#fdf5f3;justify-content:center;text-align:center"><div><b style="font-size:21px;color:#b2432c">Otherwise: withheld</b><span>INCONSISTENT, NOT REPRODUCIBLE or ACCESS DENIED, with the reason</span></div></div></div></div>"""

LANES = [("", "User"), ("azure-openai", "Controlled endpoint"), ("databricks", "Databricks SQL"), ("semantic-model", "Power BI DAX"), ("fabric", "Fabric T-SQL"), ("", "Verifier")]
STEPS = [(0, 1, "What was Western churn in Q3 2026, and why did it rise?"), (1, 1, "Resolve intent: West, 2026-Q3, compare 2026-Q2, asks why"), (1, 2, "Current release? 2026-Q3-R1"), (1, 2, "Metric view, bound parameters"), (1, 3, "Governed measure, same filters"), (1, 4, "Independent T-SQL over raw tables"), (2, 5, "4,200 / 100,000, ID digests"), (3, 5, "4,200 / 100,000, release"), (4, 5, "4,200 / 100,000, ID digests"), (5, 5, "Compare with the reference. Nine checks. Sign"), (5, 1, "VERIFIED, evidence PCA-…"), (1, 1, "Draft the text. Remove unsupported numbers and causes"), (1, 0, "4.20%, up 0.40 points. Cause not established")]
def seq():
    X = [90 + 205 * i for i in range(6)]; H = 118 + 47 * len(STEPS) + 30
    s = f'<div id=c><h1>One request, step by step</h1><p class=sub>The language model resolves intent and drafts prose. It never calculates or approves a number</p><div style="position:relative;width:1210px;height:{H}px"><svg width=1210 height={H} style="position:absolute"><defs><marker id=a markerWidth=9 markerHeight=9 refX=8 refY=4.5 orient=auto><path d="M0,0 L9,4.5 L0,9 z" fill="#3e4c59"/></marker></defs>'
    for x in X: s += f'<line x1={x} x2={x} y1=78 y2={H-14} stroke="#cbd2d9" stroke-width=1.5 />'
    t = ""
    for k, (a, b, m) in enumerate(STEPS):
        y = 122 + 47 * k
        if a == b:
            left = X[a] - (212 if a == 5 else 0); t += f'<div style="position:absolute;left:{left if a == 5 else X[a]-88}px;top:{y-21}px;width:{300 if a==5 else 385}px;background:#f1edfb;border:1.3px solid #a78bda;border-radius:6px;padding:5px 10px;font-size:13.5px">{m}</div>'
        else:
            d = 1 if b > a else -1; s += f'<line x1={X[a]} x2={X[b]-3*d} y1={y+6} y2={y+6} stroke="#3e4c59" stroke-width=1.6 marker-end="url(#a)"/>'
            t += f'<div style="position:absolute;left:{min(X[a],X[b])+8}px;top:{y-20}px;font-size:13.5px;background:#fff;padding:0 4px;white-space:nowrap">{m}</div>'
    s += "</svg>" + t
    for x, (i, n) in zip(X, LANES): s += f'<div style="position:absolute;left:{x-82}px;top:0;width:164px;height:74px;border:1.5px solid #cbd2d9;border-radius:8px;background:#fff;text-align:center;padding-top:{9 if i else 25}px;font-weight:600">{ico(i,30)+"<br>" if i else ""}{n}</div>'
    return s + "</div></div>"

e = json.loads((ROOT / "results/evidence_sample.json").read_text()); b = e["body"]
def f(k, v): return f'<div style="display:flex;gap:10px;padding:3px 0"><span style="width:118px;color:#616e7c;flex:none">{k}</span><code style="overflow-wrap:anywhere">{v}</code></div>'
def blk(c, t, why, rows): return f'<div style="display:flex;border-left:5px solid {c};background:#fafbfc;margin-bottom:10px;border-radius:0 6px 6px 0"><div style="flex:1;padding:10px 16px"><b>{t}</b>{"".join(rows)}</div><div style="width:330px;padding:12px 18px;color:#52606d;border-left:1px solid #e4e7eb;font-size:14px">{why}</div></div>'
EV = f"""<div id=c style="width:1160px"><h1>Anatomy of an evidence record</h1><p class=sub>{b['verification_id']}, from the live run. Hashes shortened</p>""" + \
 blk("#3b6fd4", "What was asked", "Binds the answer to one definition. The contract hash changes if a single word of the rule changes.", [f("metric", f"{b['metric']['id']} v{b['metric']['version']}"), f("contract", b['metric']['contract_sha256'][:24] + "…"), f("filters", "West, 2026-Q3")]) + \
 blk("#0f8b8d", "Which data", "Allows replay against the same Delta versions while they are retained.", [f("release", b['data_context']['release_id']), f("versions", f"subscriptions {b['data_context']['subscriptions_version']}, churn {b['data_context']['churn_version']}, snapshot {b['data_context']['snapshot_version']}")]) + \
 blk("#d9822b", "What ran", "Two lineages. Databricks and Power BI share one, so their agreement alone is not independent.", [f(x['engine'], f"{x['churned']:,} / {x['eligible']:,} &nbsp;{x['lineage']} &nbsp;query {x['query_hash'][:10]}…") for x in b['executions']]) + \
 blk("#7a4fd0", "What was checked", "The digests cover the sorted customer IDs, so the same count with different customers fails.", [f("checks", ", ".join(k for k, v in b['checks'].items() if v == 'PASS') + ": PASS"), f("churned IDs", b['executions'][0]['churned_digest'][:32] + "…")]) + \
 blk("#1a7f5a", "Decision and signature", "Shows who signed and that nothing changed since. It cannot show that the source data was right.", [f("status", b['status']), f("body hash", e['integrity']['body_sha256'][:32] + "…"), f("signature", "ES256 " + e['integrity']['signature'][:30] + "…")]) + "</div>"

def st(n, t, s, c="#cbd2d9", bg="#fff"): return f'<div style="flex:1;border:1.5px solid {c};background:{bg};border-radius:8px;padding:12px 14px"><div style="color:#616e7c;font-size:13px">{n}</div><b>{t}</b><div style="color:#52606d;font-size:13.5px;margin-top:3px">{s}</div></div>'
AR = '<div style="align-self:center;color:#7b8794;font-size:22px">&rarr;</div>'
DIS = f"""<div id=c style="width:1240px"><h1>Resolving a discrepancy: why 4.50% is not 4.20%</h1><p class=sub>All numbers come from the lab. The original answer is kept and is never overwritten</p>
<div class=row style="gap:8px">{st("Step 1","Preserve","An agent says 4.50%: 4,500 of 100,000","#c8553d","#fdf5f3")}{AR}{st("Step 2","Compare inputs","Same quarter, region, release and denominator")}{AR}{st("Step 3","Compare counts","4,500 against 4,200: 300 extra customers")}{AR}{st("Step 4","Compare IDs","The digests differ, so inspect the customers")}{AR}{st("Step 5","Rerun","Apply the cohort rule and link both records","#1a7f5a","#f0f8f4")}</div>
<div style="margin-top:24px;display:flex;gap:28px;align-items:center"><div style="flex:1"><b>4,500 customers in the churn events</b><div style="display:flex;height:46px;margin-top:8px;font-weight:600;font-size:14px"><div style="width:86%;background:#1a7f5a;color:#fff;display:flex;align-items:center;justify-content:center">4,160 correct</div><div style="width:5%;background:#d9822b"></div><div style="width:9%;background:#c8553d"></div></div>
<div style="display:flex;gap:26px;margin-top:10px;font-size:14px;color:#3e4c59"><span><i style="display:inline-block;width:12px;height:12px;background:#d9822b"></i> 40 moved into West and then left. They belong to East</span><span><i style="display:inline-block;width:12px;height:12px;background:#c8553d"></i> 300 joined after 1 July. Never in the opening cohort</span></div></div>
<div style="width:400px;border:1.5px solid #d9822b;background:#fff8f0;border-radius:8px;padding:12px 16px"><b>The trap</b><div style="color:#52606d;font-size:14px">Remove only the 300 joiners and the rate is exactly 4.20%, with 40 wrong customers in and 40 right ones missing. Only the ID digest catches it.</div></div></div></div>"""

FIG = {"architecture": ARCH, "request-sequence": seq(), "evidence-anatomy": EV, "discrepancy-resolution": DIS}
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page(viewport={"width": 1400, "height": 900}, device_scale_factor=1.6)
    for n, h in FIG.items():
        pg.set_content("<meta charset=utf-8>" + CSS + h); pg.locator("#c").screenshot(path=str(OUT / f"{n}.png")); print(n)
    br.close()

