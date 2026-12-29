![Proof-Carrying Analytics: verifiable and consistent AI answers across Azure Databricks and Microsoft Fabric](./docs/diagrams/blog-cover-banner.png)

# Proof-Carrying Analytics: Achieving Verifiable and Consistent AI Answers Across Azure Databricks and Microsoft Fabric

*Published: December 2026 | Hands-On Architecture & Verification Guide*

---

When organizations roll out AI agents over their data, the conversation often begins with which model to use and how to write the prompt. Business users tend to ask three simpler questions:

1. **Do all our tools mean the same thing when they say "churn"?**
2. **If we ask two different agents, do we get the same answer?**
3. **Can anyone show that the answer is right?**

This post answers them with a three-act blueprint: **Define → Execute → Verify**.

Our [first post in this series](https://github.com/masinav-msft/Databricks-Blogs), *Unity Catalog Meets OneLake*, connected Azure Databricks and Microsoft Fabric without copying data. That was about *access*. This one is about *trust*.

> **One question. Multiple AI agents. One governed business definition. One independently verified numerical answer.**

> **Please read this first: everything here is an example.**
> Contoso Telecom is a fictional company, and all customers, events and figures are synthetic. We built a lab to demonstrate a pattern. It is not a benchmark or a comparison of Databricks and Microsoft products. The "before" setup deliberately leaves out the guidance that both vendors recommend, so that the effect of adding it is visible. Your results will differ.

### What You Will Find Here

| | Section | What it covers |
| :--- | :--- | :--- |
| 1 | [The Use Case](#the-use-case-one-question-several-tools) | An example question, asked through four tools |
| 2 | [The Issue](#the-issue-a-missing-definition-not-a-broken-model) | Why capable tools can give different answers |
| 3 | [The 3-Act Framework](#the-3-act-framework-define-execute-verify) | The reference architecture, and what each platform contributes |
| 4 | [The Agents in Scope](#the-agents-in-scope) | Genie, Fabric Data Agent, Power BI and a custom agent |
| 5 | [Design Principles and Process](#five-design-principles) | How the work follows published guidance |
| 6 | [End-to-End Walkthrough](#end-to-end-walkthrough-one-question-four-personas) | Each step, with real product screens |
| 7 | [What We Observed](#what-we-observed-in-the-lab) | Example results, and how to read them |
| 8 | [Governance and Limits](#governance-security-and-limitations) | What is enforced where, and what we did not prove |
| 9 | [Best Practices for the Industry](#best-practices-for-the-industry) | Ten practices you can apply anywhere |
| 10 | [Conclusion](#conclusion-better-together-on-one-definition) | What to take away |

---

## The Use Case: One Question, Several Tools

Picture a leadership meeting at our fictional company, **Contoso Telecom**. Someone asks:

> *"What was the customer churn rate in the Western region during Q3 2026, and why did it increase compared with Q2 2026?"*

Several people look it up, each in the tool they know best. They come back with different numbers, and the rest of the meeting is about whose number to use.

In this example, Contoso's data engineers work in Azure Databricks, and its business teams use Microsoft Fabric and Power BI. Both groups have AI agents, and both answer questions about churn. It is a sensible setup, as long as everyone means the same thing by "churn".

*Churn rate* is the share of customers who leave during a period. It makes a good example because it sounds simple and is not. Our synthetic data includes situations that real churn data often has:

- customers with two lines who cancel only one
- customers who leave, come back and leave again
- customers who move region during the quarter
- the same event delivered twice
- cancellations that arrive late
- cancellations at exactly midnight on the first day of a quarter

Each one needs a decision. If nobody writes the decision down, every tool has to make its own.

**What success looks like:** every interface gives the same rate, someone can check it independently, and when it cannot be checked the system says so.

---

## The Issue: A Missing Definition, Not a Broken Model

To see the effect of a missing definition, we first gave the agents only raw tables, with no business rules. Neither vendor recommends this setup. We used it as a starting point.

![Example: Databricks Genie answering from raw tables](./docs/images/genie-baseline.png)

*Example with synthetic data. Genie, given raw tables and no churn definition, chose a reasonable one and explained it.*

Genie removed duplicate events, pointed out that Finance uses a fiscal calendar, and mentioned that a stricter customer base gives a different rate. It also counted customers who joined and left within the same quarter. Our contract excludes them, but we had not told Genie that.

![Example: Fabric Data Agent answering from raw tables](./docs/images/fabric-agent-baseline-answer.png)

*Example with synthetic data. The Fabric Data Agent, given the same raw tables and no definition, made a different reasonable choice.*

The Fabric Data Agent counted each churned customer once, chose the calendar quarter, and listed how the recorded reasons, complaints and promotions had changed. It used every customer assigned to the region as its base. Our contract uses only customers active at quarter start, but we had not told the agent that. In other runs it used the *fiscal* third quarter, because our data contains both calendars.

> **The core point:** neither agent was broken. Each one filled a gap in the question with a reasonable assumption. The gap was ours.

### Worked Example: How Assumptions Change the Number

Every rate below comes from the same synthetic scenario. In each row, only the definition or the data release changes.

| Example definition | Churned | Customers | Rate |
|---|---:|---:|---:|
| **Our contract: active at quarter start, lost every subscription** | **4,200** | **100,000** | **4.20%** |
| Late-arriving cancellations not yet loaded | 4,100 | 100,000 | 4.10% |
| Divide by customers at quarter *end* | 4,200 | 96,552 | 4.35% |
| Count customers who joined and left in the quarter | 4,500 | 100,000 | 4.50% |
| Count every churn event, including duplicates and joiners | 4,619 | 100,000 | 4.62% |
| Count any subscription that ended, including renewals | 5,597 | 100,000 | 5.60% |
| Use fiscal Q3 instead of calendar Q3 | 3,652 | 98,650 | 3.70% |
| Use the region at the time the customer left | 4,200 | 100,000 | **4.20%** |

Look at the last row. The rate is identical to ours, but **40 of its 4,200 customers are different people**: customers who moved into the West and then left, standing in for others who moved out. A test that compares only percentages would pass it. That is why we also compare the customers.

### Why the Usual Safeguards Are Not Enough on Their Own

- **Retrieval** finds the right tables. It does not say which customers count.
- **Citations** show where a number came from, not whether the definition fits.
- **Lineage** shows which columns fed the result. A mismatched denominator has perfectly good lineage.
- **An AI judge** can review the SQL, but it needs the business rule to object, and here the rule was missing.

All four are useful. They work better once there is a definition to check against.

---

## The 3-Act Framework: Define, Execute, Verify

Each act answers one of the three questions we opened with:

![Reference architecture in three acts: define, execute, verify](./docs/diagrams/3-act-architecture-diagram.png)

*Reference architecture. This is a custom pattern built on product features, not an out-of-the-box integration.*

| Act | Guiding principle | Question answered | Core technologies |
| :--- | :--- | :--- | :--- |
| **1. Define** | *Agree what the number means before any agent answers.* | Do all our tools mean the same thing? | Semantic contract, Unity Catalog metric views, mirrored catalog, Direct Lake |
| **2. Execute** | *Let the model talk, and let code calculate.* | Do different agents give the same answer? | Databricks Genie, Fabric Data Agent, Power BI, Azure OpenAI |
| **3. Verify** | *Agreement is not proof.* | Can anyone show that the answer is right? | Fabric SQL analytics endpoint, Python reference, evidence records |

**An important boundary:** in this lab, only the custom agent's answers pass through the verifier before anyone sees them. Genie, the Fabric Data Agent and Power BI use the governed definition, and we compared their answers with the reference afterwards. The verifier does not sit inside those products.

### Where Microsoft Fabric Stands Out

Fabric does two of the most important jobs in this design. It brings governed answers to business users, and it checks those answers independently.

- **It turns shared data into business answers without a copy pipeline.** One mirrored item made the Unity Catalog tables available in OneLake and created a SQL analytics endpoint automatically. We did not build a pipeline or keep a second copy of the data.
- **One definition serves both reports and AI.** A single Direct Lake semantic model holds the churn measure. Power BI and the Fabric Data Agent both use it, so a report and a conversation start from the same meaning.
- **It is where the answer gets checked.** The SQL analytics endpoint ran our second calculation, written separately over the raw tables. In our example data, it confirmed the Databricks result for all 32 combinations of region and quarter, down to the individual churned customers.
- **Its agent can be used beyond Fabric.** Once published, a Fabric Data Agent is also [available as an MCP server](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-mcp-server), so other applications can ask it questions. That is how we ran our repeated tests.

The two platforms are stronger together, and each has a clear role:

| | Azure Databricks | Microsoft Fabric |
| :--- | :--- | :--- |
| **Define** | Prepares the data and publishes the governed cohort and metric view | Implements the same contract as a Direct Lake semantic model |
| **Execute** | Genie answers questions from the metric view | The Fabric Data Agent and Power BI answer from one semantic model |
| **Verify** | Supplies the result to be checked | Runs the independent calculation over the raw tables |

### Standing on Earlier Work

The idea is not new. The name nods to *proof-carrying code* (Necula, 1997), where a program ships with a proof that the host can check. The closest recent work we found is [Proof-Carrying Numbers](https://arxiv.org/abs/2509.06902), which ties each number an AI displays to a claim and checks it when it is shown.

We use "proof" loosely. These are bounded checks with evidence attached, not a mathematical guarantee.

---

## The Agents in Scope

Three of the four interfaces are AI agents. Power BI is included because many people already get their numbers there.

| Interface | What it does | Starting point in the lab | After applying the contract |
| :--- | :--- | :--- | :--- |
| **Databricks Genie** | Turns questions into SQL | Raw tables, no guidance | Governed metric view, evidence table and short instructions |
| **Fabric Data Agent** | Turns questions into queries, such as SQL or DAX | The same raw tables, no guidance | Governed semantic model and short instructions |
| **Power BI semantic model** | Calculates a DAX measure | An example "Churn %" measure we wrote with a different definition | The governed measure |
| **Custom AI agent** | A model (GPT-4.1 mini) that calls tools | Free-form SQL on raw tables | Fixed metric queries, plus the verifier |

The Fabric Data Agent and Power BI use the same semantic model. That makes them two interfaces, not two independent opinions, which matters in Act 3.

---

## Five Design Principles

1. **Definition before agents.** Write down what the metric means, version it, and give it an owner.
2. **One copy of the data.** Keep the Delta files where Azure Databricks wrote them, and let Fabric read them through mirroring.
3. **Focused context.** Point each agent at governed metrics, not at every raw table.
4. **Independence over agreement.** Check the answer with a separate calculation that does not use the same source table.
5. **Withholding is a valid answer.** A system that can say "we cannot confirm this" is safer than one that always replies.

### The Process, Mapped to Published Guidance

We organized the work around the four functions of the [NIST AI Risk Management Framework](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/). This is our own mapping, not a compliance claim or a NIST endorsement.

| Function | In this lab | Where |
| :--- | :--- | :--- |
| **Govern** | Agree the definition, its version and who approves it | Act 1 |
| **Map** | Understand the data, its edge cases and what crosses the platform boundary | Act 1 |
| **Measure** | Calculate independently, verify and test repeatedly | Act 3 |
| **Manage** | Focus the agents, withhold what fails, keep evidence | Acts 2 and 3 |

---

## End-to-End Walkthrough: One Question, Four Personas

We follow the example question through four personas: **Business Owner**, **Data Engineer**, **AI Developer** and **Risk Reviewer**.

### Act 1: Define

#### Step 1: Write the Semantic Contract (Business Owner)

Before configuring an agent, write down what the number means. This is our example contract:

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

*Shortened example. See the [full contract](https://github.com/masinav-msft/proof-carrying-analytics/blob/main/contracts/customer_churn_rate.v1.0.yaml). Your organization may define churn differently, and that is fine. What matters is that the definition is written down and shared.*

Small details matter. Suppose a subscription ends at exactly 00:00 on 1 July. If the population rule used `>` instead of `>=`, that customer would not be in the Q3 opening population, and would not have left during Q2 either. They would disappear from both quarters.

#### Step 2: Build Test Data with Known Answers (Data Engineer)

Our [data generator](https://github.com/masinav-msft/proof-carrying-analytics/blob/main/data/generate.py) uses a fixed seed, so anyone can recreate the same synthetic data. It produces two example **releases**. The second adds cancellations that arrived late. Both are kept as Delta table versions, so the earlier one can be replayed while its files are retained.

We also wrote 15 small customer histories with the expected answer for each. For example: *two lines start together and one is cancelled. Eligible: yes. Churned: no.* These run as automated tests against the Python reference and against portable copies of the two SQL methods.

#### Step 3: Share the Data Without Copying It (Data Engineer)

Databricks writes the Delta files once. Fabric reads them through a [mirrored Azure Databricks Unity Catalog](https://learn.microsoft.com/en-us/fabric/mirroring/azure-databricks) item, which mirrors the metadata and leaves the data where it is. Changes can take [from a few seconds to several minutes](https://learn.microsoft.com/en-us/fabric/mirroring/azure-databricks) to appear in Fabric.

![Example: mirrored Unity Catalog in Fabric](./docs/images/fabric-mirror.png)

*Example from our lab workspace. The two Unity Catalog schemas, visible in Fabric without a copy pipeline.*

On the Databricks side, the definition becomes a Unity Catalog [metric view](https://learn.microsoft.com/en-us/azure/databricks/uc-semantics/metric-views/):

![Example: the governed metric view in Unity Catalog](./docs/images/dbx-metric-view.png)

*Example from our lab workspace. The governed metric, with descriptions that people and agents can read.*

> **Plan for this:** mirroring [does not support views, or tables with row-level or column-level security policies](https://learn.microsoft.com/en-us/fabric/mirroring/azure-databricks-limitations). Unity Catalog permissions [are not carried over to Fabric](https://learn.microsoft.com/en-us/fabric/mirroring/azure-databricks-security) either. Fabric has its own controls for this: workspace roles, item permissions and OneLake security. Microsoft documents [how to map Unity Catalog policies to OneLake security](https://learn.microsoft.com/en-us/fabric/mirroring/azure-databricks-tutorial). Check the current status of OneLake security, because parts of it were in preview when we wrote this. We did not test that mapping in the lab.

For that reason we store the governed *cohort* (the group of customers being measured) as a table, with one row per eligible customer per quarter, which both platforms can read. In Fabric, a Direct Lake model implements the same contract in DAX:

```dax
Eligible Customers  = DISTINCTCOUNT ( Cohort[Customer Id] )
Churned Customers   = CALCULATE ( [Eligible Customers], Cohort[Is Churned] = 1 ) + 0
Customer Churn Rate = DIVIDE ( [Churned Customers], [Eligible Customers] )
Release In Use      = MAX ( Cohort[Release Id] )
```

The last measure is unusual in a business model. It lets the verifier ask Power BI which data release it is reading.

![Example: the items deployed in Fabric](./docs/images/fabric-workspace.png)

*Example from our lab workspace. The items deployed in Fabric, including the versions we used only for testing.*

### Act 2: Execute

#### Step 1: Give Each Agent Focused Context (AI Developer)

Both vendors recommend this. Databricks describes metric views as [particularly effective for Genie](https://learn.microsoft.com/en-us/azure/databricks/genie-agents/best-practices), because they pre-define metrics and simplify the data model. Microsoft advises [selecting only what the data agent needs](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-configuration-best-practices), because irrelevant objects increase ambiguity.

We followed that advice and gave both agents the same short instructions: use the approved measure, use calendar quarters, state the counts and the data release, and do not claim a cause.

![Example: Genie using the governed metric view](./docs/images/genie-governed.png)

*Example with synthetic data. Genie using the governed metric view.*

![Example: Fabric Data Agent using the governed semantic model](./docs/images/fabric-agent-governed-answer.png)

*Example with synthetic data. The Fabric Data Agent using the governed model, with the same rate, counts and release.*

In the Genie example, the text first contains a mistyped release ID, and Genie then corrects it. The numbers were right throughout. It is a useful reminder that generated text is not the best place for audit identifiers. Keep those in a machine-written record.

#### Step 2: Add a Custom Agent That Can Withhold (AI Developer)

The custom agent runs behind an endpoint that we control, so its answer can be checked before anyone sees it:

![Example request, step by step](./docs/diagrams/request-sequence.png)

*Example request with synthetic data. The language model interprets the question and drafts the text. Fixed queries and ordinary code do the rest.*

### Act 3: Verify

#### Step 1: Calculate It Again, a Different Way (Risk Reviewer)

If Databricks and Power BI agree, what does that show? In this design, less than you might expect, because both read the same governed cohort table. If that table were wrong, they would agree on the same mistake. So we calculated the metric with three methods:

| Calculation | Reads | Method |
|---|---|---|
| Databricks SQL, and DAX on the same table | Governed cohort | Finds the moment when no other subscription is active |
| Fabric T-SQL | Raw subscriptions | Merges overlapping periods, then finds where coverage ends |
| Python reference | Raw history | Replays each customer: add one on start, subtract one on end, watch for zero |

The Python reference is calculated once per data release and stored. The verifier compares live results with it.

Where practical, each result also carries a **digest**, a SHA-256 hash of the sorted customer IDs. The same count with different customers gives a different digest. In our example, all three methods agreed on the count *and* on the individual customers.

> **It helped us straight away.** Our own first T-SQL query had a bug: when two lines started at the same moment, cancelling one looked like leaving. The customer total was right and the SQL looked fine. The independent calculation is what showed the error.

#### Step 2: Check, Then Publish, Qualify or Withhold

The endpoint runs nine checks before it answers:

| Check | Question it answers |
|---|---|
| Authorization | May this person see this region? |
| Semantics | Is this the approved metric and version? |
| Period | Did every engine use the requested quarter? |
| Snapshot | Does every engine report the approved data release? |
| Arithmetic | Does the rate equal churned divided by eligible? |
| Population | Do the eligible customers match the reference? |
| Churners | Do the churned customers match the reference? |
| Reference | Did both of those checks pass? |
| Cross-engine | Do at least two independent calculations agree? |

A figure is marked `VERIFIED` only if the customers match as well as the counts. If a system cannot be reached, the answer is withheld. No AI model takes part in the decision. The verifier does not take a majority vote, and it does not replace a number that fails.

#### Step 3: Treat "Why" as a Separate Claim

A verified rate does not explain itself. To show this, we **planted three signals in the synthetic data**. All three rise in the example quarter, but only one is built to be linked with churn:

| Example signal (planted) | Change in events | Churners per 1,000 customer-days: exposed | Not exposed | What the data supports |
|---|---:|---:|---:|---|
| Promotion expiry | +15% | 1.42 | 0.42 | An association |
| Complaint | +12% | 0.50 | 0.47 | No meaningful difference |
| Network incident | +18% | not recorded | not recorded | Cannot be assessed |

It would be easy to write "churn rose because of network incidents", since they rose the most. In this example there is no customer-level evidence for that. Even promotion expiry shows only an association. So the endpoint reports the rate as `VERIFIED` and the cause as `INSUFFICIENT EVIDENCE`.

#### Step 4: Keep the Evidence

![Example evidence record](./docs/diagrams/evidence-anatomy.png)

*Example evidence record from our lab, with synthetic data.*

The endpoint produces a signed record for each figure it checks: the question, definition, data release, queries and checks. If someone edits the record later, the signature no longer validates. A signature shows who signed and that nothing has changed since. It does not show that the source data was right.

The same evidence helps explain why two answers differ:

![Worked example: explaining two different answers](./docs/diagrams/discrepancy-resolution.png)

*Worked example with synthetic data. The original answer is kept, and the new record links to it.*

> **The main lesson:** the biggest improvement did not come from a better model or a longer prompt. It came from writing down what the number means and giving every tool the same definition.
> **Agents can only be as consistent as the definitions we give them.**

---

## What We Observed in the Lab

> **How to read these results:** they come from one environment, one metric and synthetic data, in December 2026. They show the effect of a shared definition. They do not rank products, and we did not tune either platform for performance.

### The Example Question, Repeated

We asked the example question ten times through each of the four interfaces, 40 runs in total. For Power BI, that means the equivalent DAX query.

| Setup | Runs whose rate matched the contract |
|---|---:|
| Before: definition not provided | 0 of 40 |
| After: shared definition applied | 37 of 40 |

A match means that the stated Q3 rate for the West was within 0.01 percentage points of the reference. We did not score the rest of each answer.

The first row is what you would expect. The interfaces were unlikely to match a definition they had never been given. In the second row, the other three answers were correct by plan but left out the regional total. We added one instruction asking for the total first, and rereran that agent ten more times. All ten rates matched.

### A Wider Test of the Pattern

We then built a simpler test agent and asked it 100 different questions, five times each, in three setups with the same model:

- **A:** a short summary of two of the eight quarters, and no tools
- **B:** SQL access to the raw tables, without the definition
- **C:** the governed metric only, with each Databricks result checked against the Fabric T-SQL calculation

![Example results of the wider test](./docs/diagrams/measured-benchmark.png)

*Example results: 1,500 runs of our own test agent with GPT-4.1 mini on synthetic data. It is not the full endpoint described above, and Genie, the Fabric Data Agent and Power BI are not part of this test. The Python reference was used only to score the answers.*

| | A: summary | B: SQL, definition not given | C: contract and verifier |
|---|---:|---:|---:|
| Matched the reference | 23% | 6% | 94% |
| No answer, or withheld | 73% | 20% | 6% |
| Different from the reference | 4% | 75% | 0.4%, all withheld |

*Percentages are rounded.*

These setups are not equal by design. A had no data for most quarters, and usually said so. B was never told the definition, so it had to choose its own. For questions that asked for a rate, 119 of its 140 different answers were within one percentage point of the reference: plausible numbers, which makes them hard to spot. We did not work out how many differences came from another definition and how many from a query mistake. The useful comparison is what changes when the definition is added.

C was not perfect. It declined 28 questions that it could have answered. Of those, 25 asked how many customers were active. Our tool returns that count, but its description did not say so, which is the likely reason. That was our omission.

### Testing the Checks

We introduced 13 example faults, one at a time, to see whether the checks would respond. They included a mismatched denominator, duplicate events, an outdated model, a fiscal quarter, an edited evidence record and an unsupported cause. All 13 were detected. We wrote both the faults and the checks, so this shows that the checks work as designed. It is not a detection rate for problems nobody has thought of.

Two of them are worth sharing:

- **Two tools, one shared mistake.** We gave SQL and DAX the same incorrect rule. They agreed with each other, and only the independent reference showed the problem.
- **A silent change of scope.** We queried as a test identity that may see only the West. A question about all regions returned a West-only figure, and a question about the East returned zero, not "access denied". The filter was doing its job, but a reader could misunderstand the result. So the endpoint checks the scope first and says plainly when access is denied.

The [lab guide](https://github.com/masinav-msft/proof-carrying-analytics/blob/main/LAB-GUIDE.md) links to every run, including the ones that did not go to plan.

---

## Governance, Security and Limitations

### What Is Enforced Where

| Layer | What lives here | What to know |
| :--- | :--- | :--- |
| **Semantic contract** | Metric rules, version, aliases | A business owner should approve it. The endpoint rejects other versions |
| **Unity Catalog** | Raw tables, governed cohort, metric view | Privileges apply in Databricks. Mirroring also needs `EXTERNAL USE SCHEMA` |
| **Microsoft Fabric** | Mirrored catalog, semantic model, SQL analytics endpoint | Unity Catalog permissions do not carry over, and the mirroring connection's credential [is used for all data queries](https://learn.microsoft.com/en-us/fabric/mirroring/azure-databricks-security). Set access with Fabric's permission model |
| **AI agents** | Instructions and selected sources | Instructions guide an agent. They are not a security control |
| **Custom endpoint** | Verifier and evidence | Checks the region scope it is given. In the lab we supplied that scope ourselves. A production version must take it from your identity system |

### What This Does Not Prove

- **It cannot detect wrong source data.** If an event was never recorded, every calculation misses it.
- **Our independence was limited.** One person played every persona in this lab. In production, different people should own the definition and the reference calculation.
- **The release check relies on labels.** Each engine reports a release ID, and we compare those. We record the Delta versions but do not force every query to read them, so data that changes between releases needs extra care.
- **It covers only its own output.** It does not govern answers given in a separate Genie, Fabric or Power BI session.
- **The wording check is simple.** It looks for phrases and percentages, and can miss a carefully worded claim.
- **It is one metric on synthetic data.** Test the pattern on your own metrics before relying on it.
- **Some things were not tested:** Power BI row-level security, Microsoft Purview, cost, and signing with Azure Key Vault. The lab signs with a local key, which is not suitable for production.

### Feature Status

| Component | Status when we checked, December 2026 |
|---|---|
| [Fabric Data Agent](https://learn.microsoft.com/en-us/fabric/data-science/concept-data-agent) | Generally available. We used the standard runtime |
| [Mirrored Azure Databricks Unity Catalog](https://learn.microsoft.com/en-us/fabric/mirroring/azure-databricks) | Generally available |
| [Genie Agents API](https://learn.microsoft.com/en-us/azure/databricks/ai-bi/release-notes/2026) | Create, read, update and delete are generally available |
| Unity Catalog metric views, Direct Lake | Product features. See the current documentation for status and limits |
| Contract, verifier, evidence record, custom endpoint | **Our own sample code.** Not a Microsoft or Databricks product, and not supported as one |

Features change quickly, so please check the current documentation before you build.

---

## Best Practices for the Industry

These ten practices are our recommendations, based on this lab. Where a vendor or a standards body gives similar advice, we link to it.

### Define

1. **Write the definition before you build the agent.** Cover who counts, what counts, when, and what happens at the edges.
2. **Version the definition and name an owner.** A changed definition is a new version, never a quiet edit.
3. **Say which calendar.** If fiscal and calendar quarters both exist, the answer should state which one it used.

### Execute

4. **Give agents governed metrics and focused context.** Both [Databricks](https://learn.microsoft.com/en-us/azure/databricks/genie-agents/best-practices) and [Microsoft](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-configuration-best-practices) recommend a small, well-described set of objects.
5. **Let the model talk, and let code calculate.** Language models are good at interpreting a question and explaining a result. Put the arithmetic in tested, repeatable queries.

### Verify

6. **Do not mistake agreement for proof.** Two tools reading the same table are one source. For metrics that matter, have a different person write a second calculation from the raw data.
7. **Compare members, not just totals.** A matching percentage can hide different customers.
8. **Treat "what" and "why" as separate claims.** Without causal evidence, say "associated with" and stop there.

### Operate

9. **Keep evidence for important answers.** Record the definition, data release, queries and checks. NIST describes high-integrity information as something that ["can be verified and authenticated, has a clear chain of custody"](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf).
10. **Test permissions on each platform, and let the system decline.** Access rules do not always travel with the data, and "we cannot confirm this" is better than a confident guess.

### When to Publish, Qualify or Withhold

| Decision | When |
|---|---|
| **Publish** | Definition, period, release and permissions match, and an independent calculation agrees on the count and the customers |
| **Qualify** | The number is verified but the explanation is not. Say both |
| **Withhold** | Results disagree, the data version is no longer available, or the reader is not authorized. Say why |

### Where to Start

Pick one metric that your teams often debate. Write a one-page definition and ask a business owner to approve it. Then ask one agent the same question several times, with and without that definition, and compare the answers.

---

## Conclusion: Better Together on One Definition

For organizations that use AI agents across Azure Databricks and Microsoft Fabric, trust is built in layers:

- **Define once.** Write a versioned contract, and implement it as a Unity Catalog metric view and a Direct Lake semantic model.
- **Execute everywhere.** Let Genie, the Fabric Data Agent, Power BI and custom agents work from one copy of the data and one meaning. Fabric extends the value of an existing Databricks estate to business users, without asking anyone to move their data.
- **Verify independently.** Use a second calculation, a comparison of the actual records and a signed record to move from "the tools agree" to "here is why we trust this answer".

AI agents are getting very good at producing an answer. The next step is being able to show that the answer is right, and to decline when that cannot be shown.

> **One question. Multiple AI agents. One governed business definition. One independently verified numerical answer.**

**Try it yourself:** the [lab guide](https://github.com/masinav-msft/proof-carrying-analytics/blob/main/LAB-GUIDE.md) has the scripts, queries, tests and run logs. The tests need no cloud account.

---

### About This Post

*Contoso Telecom is fictional, and all data is synthetic. Results come from one lab environment in December 2026 and will vary. This post is a community example. It is not official product documentation, a benchmark, or legal or compliance advice, and it does not imply endorsement by Microsoft, Databricks or NIST. The sample code is provided as is, without warranty. The lab and this article were prepared with the help of AI tools. Product names, logos and icons are trademarks of their respective owners and are used only to identify the products.*
