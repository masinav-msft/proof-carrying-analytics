![Proof-Carrying Analytics: Blog Cover Banner](./docs/diagrams/blog-cover-banner.png)

# Proof-Carrying Analytics: Achieving Verifiable and Consistent AI Answers Across Azure Databricks and Microsoft Fabric

*Published: December 2026 | Hands-On Architecture & Verification Guide*

---

When organizations roll out AI agents over their data, the conversation almost always begins with which model to use and how to write the prompt. In practice, business users decide whether to trust an agent on three simpler questions:

1. **Do all our tools mean the same thing when they say "churn"?**
2. **If we ask two different agents, do we get the same number?**
3. **Can anyone show that the number is right?**

This is our three-act blueprint: **Define → Execute → Verify**.

Our [first post in this series](https://github.com/masinav-msft/Databricks-Blogs), *Unity Catalog Meets OneLake*, connected Azure Databricks and Microsoft Fabric without copying data. That solved *access*. This post takes on what comes next: *trust*.

> **One question. Multiple AI agents. One governed business definition. One independently verified numerical answer.**
> *Sharing one copy of the data is not enough. Every agent also has to share one definition, and something independent has to check the result.*

### What You Will Find Here

| | Section | What it covers |
| :--- | :--- | :--- |
| 1 | [The Use Case](#the-use-case-one-question-four-answers) | One executive question, asked through four tools |
| 2 | [The Issue](#the-issue-the-model-is-not-broken-the-definition-is-missing) | Why the answers differ, and why the usual safeguards miss it |
| 3 | [The 3-Act Framework](#the-3-act-framework-define-execute-verify) | The reference architecture |
| 4 | [The Agents in Scope](#the-agents-in-scope) | Genie, Fabric Data Agent, Power BI and a custom agent |
| 5 | [Design Principles and Process](#five-design-principles-behind-this-reference-implementation) | How the work follows industry guidance |
| 6 | [End-to-End Walkthrough](#end-to-end-walkthrough-one-business-question-four-personas) | Every step, with real product screens |
| 7 | [Measured Results](#measured-results-before-and-after) | Before and after, across 1,500 benchmark runs |
| 8 | [Governance and Limits](#governance-security--limitations-reference) | What is enforced where, and what we did not prove |
| 9 | [Best Practices for the Industry](#best-practices-for-the-industry) | Ten practices to apply anywhere |
| 10 | [Conclusion](#conclusion-better-together-on-one-definition) | What to take away |

---

## The Use Case: One Question, Four Answers

Imagine a Monday leadership meeting at **Contoso Telecom**. Someone asks:

> *"What was the customer churn rate in the Western region during Q3 2026, and why did it increase compared with Q2 2026?"*

Four people open four tools. Databricks Genie says **4.50%**. The Fabric Data Agent says **3.90%**. The Power BI report says **4.66%**. The company's own AI agent says **3.58%**. The rest of the meeting is about whose number is right.

We built that situation in a live Azure Databricks workspace and a live Microsoft Fabric workspace, and asked each tool the question ten times. The right answer was **4.20%**. Across 40 runs, no tool gave it.

Contoso Telecom has 412,271 customers, four regions and three plans. Its data engineers work in Azure Databricks. Its business teams use Microsoft Fabric and Power BI. Both groups now have AI agents, and both answer questions about churn.

Many companies look like this. It is a sensible set-up, until two tools answer the same question differently.

Churn is a good test because it sounds simple and is not. The data includes what real churn data includes:

- customers with two lines who cancel only one
- customers who leave, come back and leave again
- customers who move region halfway through the quarter
- the same event delivered twice
- cancellations that arrive a week late
- cancellations at exactly midnight on the first day of a quarter

Each one forces a decision. If nobody writes the decision down, every tool makes its own.

**What success looks like:** all four interfaces give the same rate, someone can check it without trusting any of them, and when it cannot be checked the system says so.

> **About the data:** Contoso Telecom is fictional and all data is synthetic. We built it so that the correct answer is exactly 4.20% and common mistakes give other believable numbers. The agent answers were not staged. Code, queries and raw logs are in this repository. See the [lab guide](./LAB-GUIDE.md).

---

## The Issue: The Model Is Not Broken, the Definition Is Missing

Here is Genie answering from raw tables, with no shared definition:

![Genie answering 4.50% from raw tables](./docs/images/genie-baseline.png)

*Databricks Genie over raw tables: a well-reasoned answer to a slightly different question.*

This is good work. Genie removed duplicate events, noticed that Finance uses a fiscal calendar, and mentioned further down that a stricter base gives a different rate. But the headline is 4.50%, because it counted 300 customers who joined *and* left within the quarter. Nobody had told it whether they count.

Now the Fabric Data Agent over the same tables:

![Fabric Data Agent answering 3.58% from raw tables](./docs/images/fabric-agent-baseline-answer.png)

*The Fabric Data Agent over the same tables. It divided by every customer ever assigned to the region.*

It found the same 4,500 churned customers and divided them by 125,770, which includes people who left years ago. In all ten logged runs it read "Q3 2026" as *fiscal* Q3, January to March. Several of those answers never mentioned it. Three said churn had not gone up at all.

> [!IMPORTANT]
> Neither agent is broken. Each filled a gap in the question with a reasonable guess. The problem is not the model. It is the missing definition.

### Which Guess Gives Which Number

| Definition used | Churned | Customers | Rate |
|---|---:|---:|---:|
| **The agreed definition** | **4,200** | **100,000** | **4.20%** |
| Late cancellations missing (previous data release) | 4,100 | 100,000 | 4.10% |
| Midnight cancellations on 1 October included | 4,225 | 100,000 | 4.23% |
| Right churners, divided by *closing* customers | 4,200 | 96,552 | 4.35% |
| Mid-quarter joiners counted | 4,500 | 100,000 | 4.50% |
| Duplicate events counted | 4,619 | 100,000 | 4.62% |
| Joiners counted, closing customers (the old report) | 4,500 | 96,552 | 4.66% |
| Any cancelled line counts as churn | 5,597 | 100,000 | 5.60% |
| Fiscal Q3 instead of calendar Q3 | 3,652 | 98,650 | 3.70% |
| Region taken when the customer left | 4,200 | 100,000 | **4.20%** |

Look at the last row. The rate is exactly right, and the answer is wrong: **40 of its 4,200 customers are the wrong people.** They moved into the West during the quarter and then left, and they hide 40 others who moved out and then left. A test that compares only percentages passes it. That row shaped the whole design.

### Why the Usual Safeguards Miss This

- **Retrieval** finds the right tables. It does not say which customers count.
- **Citations** show where a number came from. The 4.50% answer had six sources.
- **Lineage** shows which columns fed the result. A wrong denominator has perfect lineage.
- **An AI judge** sees sensible SQL and a sensible answer. To object, it would need the business rule, and the rule is what is missing.

---

## The 3-Act Framework: Define, Execute, Verify

We structured the solution around three acts. Each one answers one of the three questions we opened with:

![Proof-Carrying Analytics: 3-Act Architecture Blueprint with official Azure Databricks, Microsoft Fabric, OneLake, Power BI and Azure OpenAI icons](./docs/diagrams/3-act-architecture-diagram.svg)

<details>
<summary><b>View Mermaid Architecture Source (with Official Service Icons)</b></summary>

```mermaid
flowchart TB
    subgraph ACT1["ACT 1 — DEFINE (1/3): One Definition on Both Platforms"]
        direction LR
        C["<b>Shared Semantic Contract</b><br/>CUSTOMER_CHURN_RATE v1.0"]
        ADB["<img src='https://raw.githubusercontent.com/masinav-msft/Databricks-Blogs/main/images/icons/azure-databricks.svg' width='34'/><br/><b>Azure Databricks</b><br/>(Unity Catalog cohort table<br/>and metric view)"]
        FAB["<img src='https://raw.githubusercontent.com/masinav-msft/Databricks-Blogs/main/images/icons/microsoft-fabric.svg' width='34'/><br/><b>Microsoft Fabric and OneLake</b><br/>(Direct Lake model,<br/>SQL analytics endpoint)"]
        C -->|"Implement"| ADB -->|"Mirror"| FAB
    end
    subgraph ACT2["ACT 2 — EXECUTE (2/3): Every Interface Uses the Governed Metric"]
        direction LR
        G["<img src='https://raw.githubusercontent.com/masinav-msft/Databricks-Blogs/main/images/icons/azure-databricks.svg' width='34'/><br/><b>Databricks Genie</b><br/>(Metric view)"]
        DA["<img src='https://raw.githubusercontent.com/masinav-msft/Databricks-Blogs/main/images/icons/data-agent.svg' width='34'/><br/><b>Fabric Data Agent</b><br/>(Semantic model)"]
        PBI["<img src='https://raw.githubusercontent.com/masinav-msft/Databricks-Blogs/main/images/icons/power-bi.svg' width='34'/><br/><b>Power BI</b><br/>(DAX measure)"]
        CA["<img src='https://raw.githubusercontent.com/masinav-msft/Databricks-Blogs/main/images/icons/azure-openai.svg' width='34'/><br/><b>Custom AI Agent</b><br/>(Fixed metric queries)"]
    end
    subgraph ACT3["ACT 3 — VERIFY (3/3): Recalculate, Compare, Publish or Withhold"]
        direction LR
        IND["<b>Independent Calculation</b><br/>(T-SQL and Python over raw data)"]
        CHK["<b>Nine Deterministic Checks</b>"]
        EV["<b>Signed Evidence Record</b>"]
        IND -->|"Compare"| CHK -->|"Sign"| EV
    end
    ACT1 ==> ACT2
    ACT2 ==> ACT3
```

</details>

| Act | Pillar | Guiding Principle | Key Question Answered | Core Technologies |
| :--- | :--- | :--- | :--- | :--- |
| **Act 1 (1/3)** | **DEFINE** | *Agree what the number means before any agent answers.* | Do all our tools mean the same thing? | Semantic contract, Unity Catalog metric views, Mirrored Catalog, Direct Lake |
| **Act 2 (2/3)** | **EXECUTE** | *Let the model talk, and let code calculate.* | Do different agents give the same number? | Databricks Genie, Fabric Data Agent, Power BI, Azure OpenAI |
| **Act 3 (3/3)** | **VERIFY** | *Agreement is not proof.* | Can anyone show that the number is right? | Fabric SQL endpoint, Python reference, evidence records |

If verification fails, the answer is withheld with a reason. The verifier never takes a majority vote, and never swaps in the "right" number. This is a custom pattern built on product features, not an out-of-the-box integration.

### Standing on Earlier Work

The idea is not new. The name nods to *proof-carrying code* (Necula, 1997), where a program ships with a proof the host can check. The closest relative we found is [Proof-Carrying Numbers](https://arxiv.org/abs/2509.06902), which ties each number an AI displays to a claim and checks it on screen. That work asks whether the displayed number matches the claim. This lab spends most of its effort one step earlier: is the claim right in the first place?

We use "proof" loosely. These are bounded checks with evidence attached, not a mathematical guarantee.

---

## The Agents in Scope

Three of the four interfaces are AI agents. The fourth, Power BI, is not. It is included because it is where most people already see the number.

| | Interface | What it does | Before: what it could see | After: what it can see |
|---|---|---|---|---|
| <img src="./docs/icons/databricks.svg" width="26" alt=""> | **Databricks Genie** | Turns questions into SQL | Nine raw tables | One governed metric view and one evidence table |
| <img src="./docs/icons/data-agent.svg" width="28" alt=""> | **Fabric Data Agent** | Turns questions into SQL or DAX | The same nine tables, through mirroring | One governed semantic model |
| <img src="./docs/icons/power-bi.svg" width="26" alt=""> | **Power BI semantic model** | Calculates a fixed DAX measure | A typical older "Churn %" measure, written for this lab | The governed measure |
| <img src="./docs/icons/azure-openai.svg" width="26" alt=""> | **Custom AI agent** | GPT-4.1 mini that calls tools | Free-form SQL on raw tables | Fixed metric queries, and a verifier that can say no |

The first two are native product experiences, tested as they are. The custom agent is different: we control its output, so it is the only one that can *withhold* an answer.

The Fabric Data Agent and Power BI use the same semantic model. That makes them two interfaces, not two independent opinions. It matters later.

---

## Five Design Principles Behind This Reference Implementation

1. **Definition before agents:** Write down what the metric means, version it, and give it an owner before configuring anything.
2. **One copy of the data:** Keep the Delta files where Azure Databricks wrote them, and let Fabric read them through mirroring.
3. **Give agents less, not more:** Point each agent at governed metrics, not raw tables.
4. **Independence over agreement:** Check the answer with a separate calculation that does not share the same source table.
5. **Withholding is a valid answer:** A system that can say "we cannot confirm this" is safer than one that always replies.

### The Process, Mapped to Industry Guidance

We followed the published guidance from both vendors and organized the work around the four functions of the [NIST AI Risk Management Framework](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/): govern, map, measure and manage. This is our own mapping, not a compliance claim.

| Function | In this project | Where |
| :--- | :--- | :--- |
| **Govern** | Agree the definition, its version and who approves it | Act 1, Step 1 |
| **Map** | Understand the data, the traps and what crosses the platform boundary | Act 1, Steps 2 and 3 |
| **Manage** | Constrain the agents, withhold what fails, keep evidence | Act 2, and Act 3, Steps 2 and 4 |
| **Measure** | Calculate independently, verify and benchmark | Act 3, Step 1, and the results |

---

## End-to-End Walkthrough: One Business Question, Four Personas

Let's follow the churn question through four personas: **Business Owner**, **Data Engineer**, **AI Developer** and **Risk Reviewer**.

---

### Act 1 — DEFINE: One Meaning on Both Platforms

#### Step 1: Write the Semantic Contract (Business Owner Persona)

Before touching an agent, write down what the number means:

```yaml
id: CUSTOMER_CHURN_RATE
version: "1.0"
population:
  rule: At least one subscription with start_ts < quarter_start
        and (end_ts is null or end_ts >= quarter_start).
region:
  rule: Region in force at quarter start.
churn_event:
  rule: First instant in the quarter after which the customer holds
        no active subscription. Count once, even after reactivation.
time:
  interval: "[quarter_start, next_quarter_start)"
rate:
  formula: distinct churned eligible customers / distinct eligible customers
  empty_denominator: undefined
```

*Shortened. See the [full contract](./contracts/customer_churn_rate.v1.0.yaml).*

The `>=` in the population rule matters. Suppose a subscription ends at exactly 00:00 on 1 July. With `>`, that customer is not in the opening population for Q3. But Q2 ended at the same instant, so they did not leave in Q2 either. They vanish from both quarters. Precise wording exposes gaps like that.

#### Step 2: Build Test Data with Known Answers (Data Engineer Persona)

The [generator](./data/generate.py) uses a fixed seed, so anyone gets the same data. It creates two **releases**: R0, cut on 2 October, and R1, which adds 100 cancellations that arrived late. Both exist as real Delta table versions, so the earlier one can be replayed.

We also wrote 15 tiny customer histories and worked out the answers by hand. For example: *two lines start together and one is cancelled. Eligible: yes. Churned: no.* They run as tests against every implementation.

#### Step 3: Mirror Unity Catalog into Fabric Without a Copy (Data Engineer Persona)

Databricks writes the Delta files once. Fabric reads them through a [mirrored Unity Catalog](https://learn.microsoft.com/en-us/fabric/mirroring/azure-databricks), which mirrors the metadata and leaves the data where it is.

![Mirrored Unity Catalog in Fabric](./docs/images/fabric-mirror.png)

*The two Unity Catalog schemas, visible in Fabric without a copy pipeline.*

On the Databricks side, the definition is a Unity Catalog [metric view](https://learn.microsoft.com/en-us/azure/databricks/uc-semantics/metric-views/):

![The governed metric view in Unity Catalog](./docs/images/dbx-metric-view.png)

*The governed metric in Catalog Explorer, with descriptions the agents can read.*

> [!WARNING]
> Microsoft documents that this mirroring [does not support views, or tables with row-level or column-level security](https://learn.microsoft.com/en-us/fabric/mirroring/azure-databricks-limitations). The metric view does not cross over. Neither would a row filter.

So we store the governed cohort as a *table*, one row per eligible customer per quarter, which both platforms can read. In Fabric, a Direct Lake model implements the same contract in DAX:

```dax
Eligible Customers  = DISTINCTCOUNT ( Cohort[Customer Id] )
Churned Customers   = CALCULATE ( [Eligible Customers], Cohort[Is Churned] = 1 ) + 0
Customer Churn Rate = DIVIDE ( [Churned Customers], [Eligible Customers] )
Release In Use      = MAX ( Cohort[Release Id] )
```

The last measure looks odd in a business model. It lets the verifier ask Power BI *which data it is reading*.

![The deployed Fabric items](./docs/images/fabric-workspace.png)

*Everything we deployed in Fabric: baseline and governed agents, semantic models and the mirrored catalog.*

---

### Act 2 — EXECUTE: Every Agent Uses the Governed Metric

#### Step 1: Give Each Agent Less, Not More (AI Developer Persona)

Both vendors advise the same thing. Databricks says metric views are [particularly effective for Genie](https://learn.microsoft.com/en-us/azure/databricks/genie-agents/best-practices) because they pre-define metrics and simplify the data model. Microsoft says to [select only what the agent needs](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-configuration-best-practices), because irrelevant objects increase ambiguity.

So Genie went from nine tables to one metric view and one evidence table, and the Fabric agent moved to one semantic model. Both got the same short instructions: use the approved measure, use calendar quarters, state the counts and the release, and never claim a cause.

![Governed Genie agent answering 4.20%](./docs/images/genie-governed.png)

*Genie on the governed metric view: 4.20%, 4,200 of 100,000.*

![Governed Fabric Data Agent answering 4.20%](./docs/images/fabric-agent-governed-answer.png)

*The Fabric Data Agent on the governed model: the same rate, counts and release.*

Look closely at the Genie answer. It first wrote release `2026-R3-R1`, which does not exist, and then corrected itself. The numbers were right, but the identifier you would need for an audit was briefly made up. Identifiers belong in a machine-written record, not in prose.

#### Step 2: Build a Custom Agent That Can Say No (AI Developer Persona)

The two native agents answer whatever they decide to answer. The custom agent runs behind a controlled endpoint, so its output can be checked before anyone sees it:

![Request sequence](./docs/diagrams/request-sequence.png)

*The language model understands the question and drafts the text. Ordinary code does everything in between.*

---

### Act 3 — VERIFY: Show That the Number Is Right

#### Step 1: Calculate It Again, a Different Way (Risk Reviewer Persona)

If Databricks and Power BI agree, how much does that prove? Here, less than you might think. Both read the same cohort table. If the table is wrong, they agree perfectly on a wrong answer. So we calculated the metric three ways:

| Calculation | Reads | Method |
|---|---|---|
| Databricks SQL, and DAX on top of it | Governed cohort | "No other subscription is active after this one ends" |
| Fabric T-SQL | Raw subscriptions | Merge overlapping periods, then find where coverage ends |
| Python reference | Raw history | Replay each customer: +1 on start, −1 on end, watch for zero |

The Python reference is the referee. We wrote it from the rules in the contract, not from the SQL.

Where the engine allows it, each result also carries a **digest**: a SHA-256 hash of the sorted customer IDs. Same count but different customers means a different digest. For the West in Q3, Databricks SQL, Fabric T-SQL and Python return the same 4,200, the same 100,000 *and* the same digest. They agree on every single customer.

> [!TIP]
> This step caught our own bug. Our first T-SQL version counted 4,971 churned customers instead of 4,100 on release R0. The denominator matched exactly and the SQL looked fine. Two window functions broke ties in a different order, so cancelling an add-on line looked like leaving. Only an independent calculation showed it.

#### Step 2: Run Nine Checks, Then Publish or Withhold

Nine checks run before anything is shown:

| Check | Question it answers |
|---|---|
| Authorization | May this person see this region? |
| Semantics | Is this the approved metric and version? |
| Period | Did every engine use the quarter that was asked for? |
| Snapshot | Did every engine read the approved release? |
| Arithmetic | Does the rate equal churned divided by eligible? |
| Population | Do the eligible customers match the reference? |
| Churners | Do the churned customers match the reference? |
| Reference | Did both of those pass? |
| Cross-engine | Do at least two *independent* calculations agree? |

The result is one of six statuses: `VERIFIED`, `PARTIALLY VERIFIED`, `INCONSISTENT`, `INSUFFICIENT EVIDENCE`, `NOT REPRODUCIBLE` or `ACCESS DENIED`.

#### Step 3: Treat "Why" as a Separate Claim

In this data, network incidents rose 18%, complaints 12% and promotion expirations 15%, just as churn rose. It is tempting to write "churn increased because of network incidents". Looking customer by customer tells a different story:

| Signal in the West, Q3 | Change in events | Churners per 1,000 customer-days: exposed | Not exposed | Reading |
|---|---:|---:|---:|---|
| Promotion expiry | +15% | 1.42 | 0.42 | Clear association |
| Complaint | +12% | 0.50 | 0.47 | No meaningful difference |
| Network incident | +18% | not recorded | not recorded | Cannot be assessed |

The most dramatic headline has no customer-level evidence at all. So the endpoint returns the rate as `VERIFIED` and the cause as `INSUFFICIENT EVIDENCE`. It can still say *where* churn rose: about 0.35 of the 0.40-point increase came from higher rates within plans, and 0.05 from a shift toward the plan with the highest churn.

#### Step 4: Keep the Evidence

![Evidence anatomy](./docs/diagrams/evidence-anatomy.png)

*A real evidence record from the lab.*

Every answer gets a signed record of the question, definition, data version, queries and checks. Change 4,200 to 3,900 and the signature no longer validates. A signature shows who signed and that nothing changed since. It says nothing about whether the source data was right.

When answers disagree, the evidence makes it possible to explain the difference instead of guessing:

![Resolving a discrepancy](./docs/diagrams/discrepancy-resolution.png)

*From 4.50% to 4.20%. The original answer is kept, and the new record links to it.*

> **The Ultimate Reveal:**
> The biggest improvement did not come from a better model, a longer prompt or more data. It came from writing down what the number means and giving every tool the same definition.
> **Agents can only be as consistent as the definitions we give them.**

---

## Measured Results: Before and After

### The Same Question, Ten Times per Interface

![Every answer given to the same question, before and after the shared contract](./docs/diagrams/measured-core-answers.png)

*Each dot is an answer we actually received. The Power BI rows are DAX queries, not a conversational agent.*

| Interface | Before | After | Median time, before → after |
|---|---:|---:|---:|
| Databricks Genie | 0 of 10 | **10 of 10** | 76 s → 40 s |
| Fabric Data Agent | 0 of 10 | **7 of 10**, then **10 of 10** with one added instruction | 51 s → 42 s |
| Power BI semantic model | 0 of 10 | **10 of 10** | 4 s → 4 s |
| Custom AI agent | 0 of 10 | **10 of 10** | 25 s → 12 s |

We also tried 20 different wordings of the question. Genie gave the right regional rate on 19, the Fabric Data Agent on 19 and the custom agent on 20. The two misses were an omission and a query that returned nothing. Neither was a wrong number.

### A Hundred Questions, 1,500 Runs

One question proves little. So we ran 100 different questions, five times each, in three set-ups with the same model:

- **A:** the model gets a correct summary of two quarters, and no tools.
- **B:** the model can query the raw tables with SQL and cites its sources.
- **C:** the model can only call the governed metric, and the result is verified.

![Benchmark results](./docs/diagrams/measured-benchmark.png)

*Outcomes of 1,500 runs with GPT-4.1 mini.*

| | A: summary | B: SQL tool | C: contract and verifier |
|---|---:|---:|---:|
| Correct | 23% | 6% | **94%** |
| Wrong | 4% | 75% | 0.4%, all withheld |
| Median time | 1.1 s | 16.5 s | 4.2 s |
| Mean tokens | 315 | 6,556 | 718 |

**Tools without a definition were the worst option.** B was slower, used about nine times the tokens of C, and was wrong three times out of four, with citations.

**The verifier published no wrong answers.** C produced two, and both were withheld. Two is a tiny sample, so do not read it as an error rate.

**C was not perfect.** It declined 28 questions it could have answered, mostly "how many customers were active". The tool returned that count, but its description did not say so, and the model believed the description.

To avoid marking our own homework, C's verifier used the Fabric T-SQL calculation, and scoring used the separate Python reference.

### What It Costs in Time

![Latency](./docs/diagrams/measured-latency.png)

*Interfaces ran in parallel against one small serverless warehouse, so treat these as indicative.*

All three AI agents got faster, probably because they stop exploring and write simpler queries. The independent check added about 3 seconds in the benchmark, the first time each region and quarter was needed. We have no currency figure, because billing data had not arrived when we finished.

### Trying to Break It

We injected thirteen faults, one at a time. "Live" means a real query ran on Databricks or Fabric with the fault present. "Record" means we altered a copy of a real result.

| # | Fault | Type | What happened |
|---|---|---|---|
| 1 | Closing customers as denominator (4.35%) | Live | Rejected: 3,448 customers short |
| 2 | Duplicate events counted (4.62%) | Live | Rejected: 419 too many |
| 3 | Stale Power BI model (4.10%) | Live | Rejected: old data release |
| 4 | Two users with different permissions | Live | Rejected: 100,000 against 318,830 customers |
| 5 | Fiscal quarter used (3.70%) | Live | Rejected: wrong period |
| 6 | Unapproved metric version | Record | Rejected |
| 7 | Text says 4.60%, counts say 4.20% | Record | Rejected: arithmetic fails |
| 8 | Late data arrives after publication | Live | Old answer superseded and linked, not overwritten |
| 9 | "Caused by network incidents" added | Record | Sentence removed, rate kept |
| 10 | Evidence edited after signing | Record | Signature rejected |
| 11 | Requested table version not available | Live | `NOT REPRODUCIBLE`, no substitution |
| 12 | SQL and DAX share the same wrong rule (4.50%) | Live | Rejected by the reference |
| 13 | Right rate, 40 wrong customers (4.20%) | Live | Rejected by the digest |

All 13 were caught. We wrote both the faults and the checks, so this shows that the checks work as designed. It is not a detection rate for faults nobody has thought of.

**Fault 12 deserves a second look.** Databricks and Power BI agreed on 4,500 customers. If your rule is "two platforms agree, so publish", you publish a wrong number with high confidence.

**So does fault 4.** We signed in with a West-only identity. Asking for all regions returned 4.20%, silently covering only the West. Asking for *East* returned zero customers: not "denied", just zero. An agent would happily report that there are no customers in the East. So the endpoint checks permission first, and says `ACCESS DENIED` with no numbers.

---

## Governance, Security & Limitations Reference

### What Stays Where and Who Governs What?

| Layer | What Lives Here | Identity | What Is Enforced |
| :--- | :--- | :--- | :--- |
| **Semantic contract** | Metric rules, version, aliases | Business owner approves | An unapproved version is rejected |
| **Azure Databricks Unity Catalog** | Raw tables, governed cohort, metric view | Microsoft Entra ID | `USE SCHEMA`, `SELECT`, and `EXTERNAL USE SCHEMA` for mirroring |
| **Microsoft Fabric** | Mirrored catalog, semantic models, SQL endpoint | Microsoft Entra ID | Fabric roles and permissions. **Unity Catalog row and column policies do not carry over** |
| **AI agents** | Instructions and selected sources | The calling user | Only governed objects are selected |
| **Controlled endpoint** | Verifier and evidence | The calling user's authorized regions | Permission is checked first. A denied request returns no numbers |

### Key Limitations to Keep in Mind (As of December 2026)

- **It cannot detect wrong source data.** If a cancellation was never recorded, every calculation misses it.
- **The independence is limited.** Three methods, but one person wrote them all and played every persona, including the business owner. A misreading of the contract could be repeated three times.
- **It governs only its own output.** It cannot stop someone reading a different number in a separate chat.
- **The wording check is simple.** It matches phrases and percentages, and a cleverly worded causal claim will get past it.
- **It is one metric on synthetic data.** A stronger model might do better in set-up B, though a better guess at an unwritten rule is still a guess.
- **Some things were not tested:** Power BI row-level security, Microsoft Purview, and signing with Azure Key Vault, which tenant policy blocked. The lab signs with a local key.

### What We Learned the Hard Way

- **An API disappeared.** The Fabric Data Agent's Assistants-style endpoint returned `410 Gone`. We moved to its MCP endpoint, which works well but does not return the generated query.
- **Our first Fabric baseline was unfair.** We had configured its data source incorrectly through the API, and noticed only when the portal showed a warning. We fixed it and reran. It scored 0 of 10 both times, and both sets are in the repository.
- **Our scoring was wrong too.** We used a language model to read numbers out of answers, and twice it picked up one plan's 4.02% as the regional rate. We found that by reading the answers.
- **Simple statistics misled us.** Our first analysis showed that customers who *complained* churned about half as often. It was an illusion: someone who leaves in week one has little time to complain. Measuring per customer-day fixed it.
- **We expected stale data and did not get it.** 16 seconds after we published a new release in Databricks, Fabric already had it. That is one observation, not a guarantee.

### Feature Status

| Component | Status, December 2026 |
|---|---|
| [Fabric Data Agent](https://learn.microsoft.com/en-us/fabric/data-science/concept-data-agent) | Generally available. We used the standard runtime |
| [Genie Agents API](https://learn.microsoft.com/en-us/azure/databricks/ai-bi/release-notes/2026) | Create, read, update and delete are generally available |
| Metric views, mirrored Unity Catalog, Direct Lake | Product features. Check current documentation for status and limits |
| Contract, verifier, evidence record, controlled endpoint | **Custom code**, in the repository |

---

## Best Practices for the Industry

These ten come from what worked and what failed here. Where a vendor or standards body gives the same advice, we link to it.

### Define

1. **Write the definition before you build the agent.** Cover who counts, what counts, when, and what happens at the edges. In this lab it was the cheapest step and gave the biggest improvement.
2. **Version the definition and name an owner.** A changed definition is a new version, never a quiet edit. The business approves the meaning, and engineers implement it.
3. **Say which calendar.** "Q3" meant January to March to one agent and July to September to another. If fiscal and calendar quarters both exist, the agent must state which one it used.

### Constrain

4. **Give agents governed metrics, not raw tables.** [Databricks](https://learn.microsoft.com/en-us/azure/databricks/genie-agents/best-practices) and [Microsoft](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-configuration-best-practices) both recommend a small, focused set of objects. Here, raw access was right 6% of the time and governed access 94%.
5. **Let the model talk, and let code calculate.** Language models are good at understanding a question and explaining a result. The arithmetic belongs in tested, repeatable queries.

### Verify

6. **Do not mistake agreement for proof.** Two tools reading the same table are one source. Have a different person write a second calculation, from the raw data.
7. **Compare members, not just totals.** A matching percentage can hide the wrong customers. Compare a hash of the IDs.
8. **Treat "what" and "why" as separate claims.** A correct rate does not validate its explanation. Unless you have causal evidence, say "associated with" and stop there.

### Operate

9. **Attach evidence to every answer.** Record the definition, data release, queries and checks. NIST describes high-integrity information as something that ["can be verified and authenticated, has a clear chain of custody"](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf). Test permissions on each platform separately, because they do not travel with the data.
10. **Let the system say "I can't confirm that".** Count a withheld answer as a success when the alternative is a wrong one. Then benchmark regularly with many questions, repeated runs and published failures.

### When to Publish, Qualify or Withhold

| Decision | When |
|---|---|
| **Publish** | Definition, period, release and permissions match, and an independent calculation agrees on the count *and* the customers |
| **Qualify** | The number is verified but the explanation is not. Say both |
| **Withhold** | Engines disagree, the data version is gone, or the reader is not authorized. Say why |

### Where to Start on Monday

Pick the one metric your teams argue about most. Write a one-page definition and get a business owner to approve it. Point one agent at it and ask the same question ten times, before and after. You will know within a day whether you have this problem.

---

## Conclusion: Better Together on One Definition

For organizations running AI agents on both Azure Databricks and Microsoft Fabric, trust is built in layers:

- **Define once:** A versioned contract, implemented as a Unity Catalog metric view and a Direct Lake semantic model, took correct answers from 0 of 40 runs to 37 of 40. One added instruction closed the gap.
- **Execute everywhere:** Mirroring lets Genie, the Fabric Data Agent, Power BI and custom agents work from one copy of the data and one meaning.
- **Verify independently:** A second calculation, a comparison of the actual customers and a signed record turn "the tools agree" into "the answer is right, and here is why".

AI agents are getting very good at producing an answer. The harder and more valuable skill is showing that the answer is right, and declining when it cannot be shown.

> **One question. Multiple AI agents. One governed business definition. One independently verified numerical answer.**

**Try it yourself:** the [lab guide](./LAB-GUIDE.md) has every script, query, test and raw run log. The tests need no cloud account.

---

*Synthetic data. Results come from one environment in December 2026 and are not a product benchmark. Product names and icons belong to their owners.*
