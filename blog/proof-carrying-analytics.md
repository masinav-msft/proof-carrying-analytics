# Proof-Carrying Analytics: Achieving Verifiable and Consistent AI Answers Across Azure Databricks and Microsoft Fabric

*Engineering a cross-platform verification framework for Azure Databricks, Microsoft Fabric and enterprise AI agents*

> **One question. Multiple AI agents. One governed business definition. One independently verified numerical answer.**

I asked four analytics interfaces the same question about the same data:

> What was the customer churn rate in the Western region during Q3 2026, and why did it increase compared with Q2 2026?

Databricks Genie said 4.50%, or that it had no data. A Fabric data agent said 3.90%, and on other runs 3.13%, 3.15%, 3.30% and 3.69%. A legacy Power BI measure said 4.66% every time. A custom agent said 3.58%, 0.00% and, once, 1,046.51%.

The right answer was 4.20%. Across 40 runs, nobody gave it.

I then put one shared definition behind all four interfaces and asked again. 37 of 40 runs answered 4.20%. The other three gave correct plan-level figures but left out the regional rate, and one added instruction fixed that. No governed run in that test gave a wrong number.

This article shows how I built that, what it took to *prove* the answer instead of just agreeing on it, and what went wrong along the way. Everything ran in a live Azure Databricks workspace and a live Microsoft Fabric workspace. The code, queries and raw run logs are [in this repository](../README.md).

![Every answer given to the same question, before and after the shared contract](../docs/diagrams/measured-core-answers.png)

*Figure 1. Measured results: ten runs per interface, before and after. The Power BI rows are DAX queries, not a conversational agent.*

**About the data.** Contoso Telecom is fictional and every row is synthetic. I built the West region so that the correct answer is exactly 4.20%, and so that common mistakes give other believable numbers. The agent answers were not staged. I recorded whatever came back.

## The problem is not the model. It is the definition

Here is Genie answering from raw operational tables, with no shared metric definition:

![Genie answering 4.50% from raw tables](../docs/images/genie-baseline.png)

*Figure 2. Databricks Genie over raw tables. A well-reasoned answer to a slightly different question.*

This is good work. Genie removed duplicate events, noticed that Finance uses a fiscal calendar, and mentioned further down that counting only customers in the opening base gives a different rate. But the headline is 4.50%, because it counted 300 customers who joined *and* left within the quarter. Nobody had told it whether they count.

Now the Fabric data agent over the same tables:

![Fabric data agent answering 3.58% from raw tables](../docs/images/fabric-agent-baseline-answer.png)

*Figure 3. The Fabric data agent over the same raw tables. It divided by every customer ever assigned to the region.*

It found the same 4,500 churned customers and divided them by 125,770, which includes people who left years ago. In all ten logged runs it read "Q3 2026" as *fiscal* Q3, meaning January to March, and most often answered 3.90%. Several of those answers simply said "Q3 2026" and never mentioned the fiscal calendar. Three said churn had not gone up at all.

Neither agent is broken. Each one filled a gap in the question with a reasonable guess. I worked out which guess produces which number:

| Definition used | Churned | Customers | Rate |
|---|---:|---:|---:|
| **Contract v1.0** | **4,200** | **100,000** | **4.20%** |
| Late-arriving cancellations missing (previous data release) | 4,100 | 100,000 | 4.10% |
| Cancellations at exactly midnight on 1 October included | 4,225 | 100,000 | 4.23% |
| Right churners, divided by *closing* customers | 4,200 | 96,552 | 4.35% |
| Mid-quarter joiners counted as churners | 4,500 | 100,000 | 4.50% |
| Duplicate events counted | 4,619 | 100,000 | 4.62% |
| Joiners counted, divided by closing customers (the legacy report) | 4,500 | 96,552 | 4.66% |
| Any cancelled line counts as churn | 5,597 | 100,000 | 5.60% |
| Fiscal Q3 instead of calendar Q3 | 3,652 | 98,650 | 3.70% |
| Region taken when the customer left | 4,200 | 100,000 | **4.20%** |

Look at the last row. It gives exactly the right rate, and it is wrong: **40 of its 4,200 customers are the wrong people.** They moved into the West during the quarter and then left, and they hide 40 others who moved out and then left. If your test compares only percentages, it passes. This row shaped the whole design.

### Why the usual safeguards miss this

- **Retrieval** finds the right tables. It does not say which customers count.
- **Citations** show where a number came from. The 4.50% answer had six sources.
- **Lineage** shows which columns fed the result. The wrong denominator has perfect lineage.
- **An LLM judge** sees sensible SQL and a sensible answer. It would need the business rule to object, and the rule is the thing that is missing.

## The design: three layers

![Architecture](../docs/diagrams/architecture.png)

*Figure 4. Reference architecture. This is a custom pattern built on product features, not an out-of-the-box integration.*

**Layer 1 is a shared semantic contract.** It is a versioned text file that defines the metric. Each engine implements it and no engine owns it.

**Layer 2 is deterministic execution.** Databricks SQL, Power BI DAX and Fabric T-SQL run fixed, parameterised queries on the same data release. The language model never writes the calculation.

**Layer 3 is independent verification.** A separate program recalculates the answer from raw event history, compares counts and customer IDs, checks the wording, and signs the result.

If verification fails, the answer is withheld with a reason. The verifier never takes a majority vote and never swaps in the "right" number.

### Prior work

The idea is not new, and I do not claim it is. The name nods to *proof-carrying code* (Necula, 1997), where a program ships with a proof that the host can check. The closest relative I found is [Proof-Carrying Numbers](https://arxiv.org/abs/2509.06902), a protocol that ties each number an LLM displays to a structured claim and verifies it when it is rendered. That work asks whether the displayed number matches the claim. This lab spends most of its effort one step earlier: is the claim itself right, when two platforms calculate it?

I use "proof" loosely. What follows is a set of bounded checks with evidence attached. It is not a mathematical guarantee of business truth.

## Step 1: write the contract

Before configuring any agent, write down what the number means:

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

*Shortened. The [full contract](../contracts/customer_churn_rate.v1.0.yaml) also covers aliases, precision and scope.*

The `>=` in the population rule matters. Suppose a customer's subscription ends at exactly 00:00 on 1 July. With `>`, they are not in the Q3 opening population. But Q2 ended at that same instant, so they did not leave in Q2 either. They vanish from both quarters. Writing the rule precisely exposed that gap before any query existed.

In a real organisation, a business owner approves this file. In this lab I played both roles, which is a limitation I return to later.

## Step 2: build the data, with the traps included

The [generator](../data/generate.py) uses a fixed seed and creates 412,271 customers, 476,196 subscriptions, four regions and eight quarters. It includes what real churn data includes: duplicate events, late arrivals, reactivations, customers with two lines, same-instant renewals, region moves, events with no customer ID, and cancellations at exactly midnight.

The data arrives in two **releases**. R0 was cut on 2 October. R1 adds 100 cancellations that arrived late. I loaded R0 first and then merged R1, so both exist as real Delta table versions and R0 can be replayed.

I also wrote 15 tiny customer histories and worked out the right answers by hand. They run as tests against all three implementations. For example: *customer has two lines that start together and cancels one. Eligible: yes. Churned: no.*

## Step 3: one copy of the data, two platforms

The Delta files are written once by Databricks. Fabric reads them through a [mirrored Azure Databricks Unity Catalog](https://learn.microsoft.com/en-us/fabric/mirroring/azure-databricks) item, which mirrors metadata and leaves the data where it is.

![Mirrored Unity Catalog in Fabric](../docs/images/fabric-mirror.png)

*Figure 5. The two Unity Catalog schemas, visible in Fabric without a copy pipeline.*

In Databricks, the governed definition is a Unity Catalog [metric view](https://learn.microsoft.com/en-us/azure/databricks/uc-semantics/metric-views/):

```yaml
measures:
  - name: churn_rate
    expr: COUNT(DISTINCT customer_id) FILTER (WHERE is_churned = 1)
          / NULLIF(COUNT(DISTINCT customer_id), 0)
    comment: "CUSTOMER_CHURN_RATE v1.0 as a fraction. Multiply by 100 for percent."
    synonyms: ["churn", "attrition rate", "customer churn"]
```

![The governed metric view in Unity Catalog](../docs/images/dbx-metric-view.png)

*Figure 6. The metric view in Catalog Explorer.*

One limit decides the design here. Microsoft documents that this kind of mirroring [does not support views, or tables with row-level or column-level security](https://learn.microsoft.com/en-us/fabric/mirroring/azure-databricks-limitations). So the metric view does not reach Fabric, and neither would a row filter. That is why I materialise the governed cohort as a table, `customer_quarter_snapshot`, with one row per eligible customer per quarter. Both platforms can read it.

In Fabric, a Direct Lake semantic model implements the same contract in DAX:

```dax
Eligible Customers  = DISTINCTCOUNT ( Cohort[Customer Id] )
Churned Customers   = CALCULATE ( [Eligible Customers], Cohort[Is Churned] = 1 ) + 0
Customer Churn Rate = DIVIDE ( [Churned Customers], [Eligible Customers] )
Release In Use      = MAX ( Cohort[Release Id] )
```

The last measure looks odd in a business model, but it matters. It lets the verifier ask Power BI *which data it is actually reading*.

![The deployed Fabric items](../docs/images/fabric-workspace.png)

*Figure 7. The Fabric items: baseline and governed agents, three semantic models and the mirrored catalog.*

## Step 4: point the agents at the definition

The governed Genie agent sees the metric view and one evidence table. The governed Fabric agent sees the semantic model. Both get the same short instructions: use the approved measure, use calendar quarters, state the counts and the release, and never claim a cause.

![Governed Genie agent answering 4.20%](../docs/images/genie-governed.png)

*Figure 8. Genie on the governed metric view: 4.20%, 4,200 of 100,000.*

![Governed Fabric data agent answering 4.20%](../docs/images/fabric-agent-governed-answer.png)

*Figure 9. The Fabric data agent on the governed model: the same rate, counts and release.*

Look closely at Figure 8. Genie first wrote release `2026-R3-R1`, which does not exist, and then corrected itself: "Please disregard the stray '2026-R3-R1' wording above." The numbers were right. The identifier you would need to audit them was briefly made up. That is a good reason to keep identifiers in a machine-written record and not in prose.

So a shared definition fixes most of the problem. If you do only one thing after reading this, do that. But agreement is not proof, and that is what the third layer is for.

## Step 5: calculate the answer again, a different way

If Databricks SQL and Power BI agree, how much does that tell you? Here, less than you might think. Both read `customer_quarter_snapshot`. If the snapshot is wrong, they agree perfectly on a wrong answer.

So I calculated the metric three ways:

| Calculation | Reads | Method |
|---|---|---|
| Databricks SQL, and DAX on top of it | Governed snapshot | "No other subscription is active after this one ends" |
| Fabric T-SQL | Raw subscriptions | Merge overlapping periods into continuous coverage, then find where it ends |
| Python reference | Raw event history | Replay each customer: +1 on start, −1 on end, and watch for zero |

The Python reference is the referee. I wrote it from the rules in the contract, not from the SQL. It never reads the snapshot, the churn events or any agent's answer.

Each engine that can also returns a **digest**: a SHA-256 hash of the sorted customer IDs. Two results with the same count but different customers have different digests.

```sql
sha2(array_join(array_sort(collect_list(customer_id)), ','), 256)   -- Databricks
```

For the West in Q3, Databricks SQL, Fabric T-SQL and Python all return 4,200 of 100,000 *and* the same digest, `17b5e374…`. They agree on the rate, and they agree on every single customer.

### It caught my own bug first

The first time I ran the T-SQL version, it reported 4,971 churned customers instead of 4,100 on release R0. The denominator matched exactly: 100,000.

The bug was mine. Two window functions broke ties in a different order. When a customer's main line and add-on line started at the same instant, the query split one coverage period into two, so cancelling the add-on looked like leaving. The result was plausible, the SQL looked fine, and the denominator was perfect. Only an independent calculation showed the error. I kept [a record of it](../results/genuine_defect_tsql.json).

After that I added a property-based test. It generates random customer histories and checks that all three methods agree on each one.

## Step 6: verify, then publish

![Request sequence](../docs/diagrams/request-sequence.png)

*Figure 10. One request through the controlled endpoint.*

The controlled endpoint uses a language model for two jobs: understanding the question and drafting the text. Everything between those is ordinary code. Before anything is published, nine checks run:

| Check | Question it answers |
|---|---|
| Authorization | May this person see this region? |
| Semantics | Is this the approved metric and version? |
| Period | Did every engine use the quarter that was asked for? |
| Snapshot | Did every engine read the approved release? |
| Arithmetic | Does the rate equal churned divided by eligible? |
| Population | Do the eligible count and customer IDs match the reference? |
| Churners | Do the churned count and customer IDs match the reference? |
| Reference | Did both of those pass? |
| Cross-engine | Do at least two *independent* calculations agree? |

The outcome is one of six statuses: `VERIFIED`, `PARTIALLY VERIFIED`, `INCONSISTENT`, `INSUFFICIENT EVIDENCE`, `NOT REPRODUCIBLE` or `ACCESS DENIED`.

### Every answer carries its evidence

![Evidence anatomy](../docs/diagrams/evidence-anatomy.png)

*Figure 11. A real evidence record from the lab.*

The record is put into a canonical form, hashed and signed. Change 4,200 to 3,900 and the signature no longer validates. A signature shows who signed and that nothing changed since. It says nothing about whether the source data was right.

### "Why" needs its own evidence

A verified rate does not explain itself. In the synthetic data, network incidents rose 18%, complaints 12% and promotion expirations 15%, just as churn rose. It is tempting to write "churn increased because of network incidents".

So I looked at customer level, comparing churn among customers exposed to each signal with everyone else in the West in Q3:

| Signal | Change in events | Churners per 1,000 customer-days: exposed | Not exposed | Reading |
|---|---:|---:|---:|---|
| Promotion expiry | +15% | 1.42 | 0.42 | Clear association |
| Complaint | +12% | 0.50 | 0.47 | No meaningful difference |
| Network incident | +18% | not recorded | not recorded | Cannot be assessed |

The most dramatic headline, network incidents, has no customer-level evidence at all.

This table also taught me something. My first version compared simple percentages, and it showed that customers who *complained* churned about half as often. That was an illusion. Someone who leaves in week one has little time to complain, so complainers are mostly people who stayed. Statisticians call this immortal time bias. Measuring per customer-day removes it.

We can also say *where* churn rose. About 0.35 of the 0.40-point increase came from higher rates within plans. The other 0.05 came from a shift toward Prepaid Flex, which has the highest churn. That describes the change. It does not name a cause.

The endpoint therefore returns the rate as `VERIFIED`, the comparison as `VERIFIED` and the cause as `INSUFFICIENT EVIDENCE`. A simple guard removes sentences that claim a cause without qualification, and sentences with percentages that no verified claim supports.

## Working through a disagreement

![Resolving a discrepancy](../docs/diagrams/discrepancy-resolution.png)

*Figure 12. From 4.50% to 4.20%, without guessing.*

Suppose an agent reports 4.50%. Do not start with rounding. Start by keeping the original answer. Then compare the inputs, then the counts, then the customers.

The counts show 300 extra customers. If you stop there and remove 300 mid-quarter joiners, you get 4,200, and the rate matches. But the digests still differ, because 40 of the remaining customers moved into the West during the quarter. Fix the region rule as well, and the digests match. Then link the new evidence record to the failed one.

If you cannot explain a difference, the right output is `INCONSISTENT`. Replacing the number with 4.20% because you expect 4.20% defeats the purpose.

## Trying to break it

I injected the twelve failures from the test plan, one at a time, plus the "right rate, wrong customers" case. "Live" means a real query ran against Databricks or Fabric with the fault present. "Record" means I altered a copy of a real result.

| # | Failure | Type | What happened |
|---|---|---|---|
| 1 | Closing population as denominator (4.35%) | Live | Rejected: 3,448 customers short |
| 2 | Duplicate events counted (4.62%) | Live | Rejected: 419 too many |
| 3 | Stale Power BI model (4.10%) | Live | Rejected: model reads R0, approved release is R1 |
| 4 | Two users with different permissions | Live | Rejected: 100,000 against 318,830 customers |
| 5 | Fiscal quarter used (3.70%) | Live | Rejected: wrong period |
| 6 | Unapproved metric version | Record | Rejected |
| 7 | Text says 4.60%, counts say 4.20% | Record | Rejected: arithmetic fails |
| 8 | Late data arrives after publication | Live | R0 rejected as current. New record supersedes the old one |
| 9 | "Caused by network incidents" added | Record | Sentence removed, rate kept |
| 10 | Evidence edited after signing | Record | Signature rejected |
| 11 | Requested table version not available | Live | `NOT REPRODUCIBLE`. No substitution |
| 12 | SQL and DAX share the same wrong rule (4.50%) | Live | Rejected by the reference |
| 13 | Right rate, 40 wrong customers (4.20%) | Live | Rejected by the ID digest |

All 13 were detected. I wrote both the faults and the checks, so read this as "the checks work as designed", not as a detection rate for unknown failures.

Case 12 deserves a second look. Databricks SQL and Power BI DAX agreed on 4,500 customers. If your rule is "two platforms agree, so publish", you publish a wrong number with high confidence.

### Permissions do not travel with the data

I tested three identities in Databricks: an analyst with all regions, a West-only service principal, and one with no access.

The third was refused, as you would hope. The West-only identity was more interesting. Asking for all regions returned 4.20%, because it silently covered only the West. Asking for *East* returned zero customers: not "denied", just zero. An agent would happily report "there were no customers in the East".

So the endpoint checks the scope *before* running a query and returns `ACCESS DENIED` with no numbers. And because mirroring does not carry row-level policies across, you must define and test security separately in Fabric. I did not test Power BI row-level security in this lab.

## Does it hold up beyond one question?

One question asked many times proves little, so I ran a benchmark: 100 different questions, five times each, in three set-ups, using GPT-4.1 mini. That is 1,500 runs.

- **A:** the model gets a correct summary of two quarters. No tools.
- **B:** the model can query the raw tables with SQL and cites its sources. No contract.
- **C:** the model can only call the governed metric, and the result is verified.

![Benchmark results](../docs/diagrams/measured-benchmark.png)

*Figure 13. Outcomes of 1,500 runs.*

| | A: summary | B: SQL tool | C: contract and verifier |
|---|---:|---:|---:|
| Correct | 114 (23%) | 28 (6%) | 470 (94%) |
| No answer or withheld | 364 | 98 | 28 |
| Wrong | 22 | 374 (75%) | 2, both withheld |
| Median time | 1.1 s | 16.5 s | 4.2 s |
| Mean tokens | 315 | 6,556 | 718 |

**Tools without a definition were the worst option.** B was slower, used about nine times the tokens of C, and was wrong in 75% of runs, with citations. The summary-only model at least knew when it did not know.

**The verifier published no wrong answers.** False acceptance was 0 of 2 and false rejection was 0 of 470. Two is a tiny sample, so do not quote the first figure as a rate.

**C was not perfect.** It declined 28 questions it could have answered, mostly "how many customers were active". The tool returned that count, but its description did not say so, and the model believed the description. That is my mistake, and a cheap one to fix.

To avoid marking my own homework, C's verifier used the Fabric T-SQL calculation, and scoring used the separate Python reference.

### Rephrasing the question

I also asked the governed interfaces 20 different wordings of the original question. Genie gave the right regional rate on 19, Fabric on 19 and the controlled endpoint on 20. Genie's miss was plan-level detail without the total. Fabric's was a query that returned nothing, which it said openly. None gave a wrong number.

### What it costs

![Latency](../docs/diagrams/measured-latency.png)

*Figure 14. Time per question in the core test. All interfaces ran in parallel against one 2X-Small serverless warehouse, so treat these as indicative.*

Governed answers were faster than ungoverned ones for all three AI agents, probably because the agent stops exploring and writes a simpler query. An independent T-SQL check added about 3 seconds in the benchmark, the first time each region and quarter was needed. After that it was reused for the same release.

I do not have a currency figure. Databricks billing data had not arrived when I finished, and I would rather leave a gap than estimate.

## What went wrong

A write-up with no problems is not very useful, so here are mine.

- **An API disappeared.** The Fabric data agent's Assistants-style endpoint returned `410 Gone`. I moved to its MCP endpoint, which works well but does not return the generated query.
- **My first Fabric baseline was unfair.** I had set up the agent's source tree incorrectly through the API, and only noticed when the portal showed a warning. I fixed it and reran. It scored 0 of 10 both times, and both sets are in the repository.
- **My scoring was wrong too.** I used a language model to read numbers out of free-text answers. It twice reported the Standard plan's 4.02% as the regional rate. I found this by reading the answers, corrected the prompt and re-scored. The first extraction is still in the logs.
- **I expected stale data and did not get it.** I published release R1 and polled Fabric. At the first check, 16 seconds later, it already had the new data. I had to build a deliberately stale model to test case 3. This is one observation, not a guarantee.
- **Policy stopped me using Key Vault.** The tenant blocks public access to key vaults, so evidence is signed with a local key. The repository includes a Key Vault signer, but it is untested.

## What this does not prove

- **It cannot detect wrong source data.** If the CRM never recorded a cancellation, every calculation misses it.
- **The independence is limited.** Three methods, but one author. If I misread the contract, I may have misread it three times. In production, a second person should write the reference, and a business owner should approve the definition.
- **The narrative guard is simple.** It matches words. It checks percentages but not other numbers, and it will miss a cleverly worded causal claim.
- **It only governs its own output.** The endpoint can withhold an answer. It cannot stop someone reading a different number in a separate Genie or Fabric chat.
- **It is one metric on synthetic data.** Churn is a hard metric, but it is still one. A stronger model might do better in set-up B, though a better guess at an unwritten rule is still a guess.
- **Replay has an expiry date.** Delta time travel works only while the old files are retained.

## What is supported and what I built

| Component | Status, December 2026 |
|---|---|
| [Fabric data agent](https://learn.microsoft.com/en-us/fabric/data-science/concept-data-agent) | Generally available. I used the standard runtime |
| [Genie Agents API](https://learn.microsoft.com/en-us/azure/databricks/ai-bi/release-notes/2026) | Create, read, update and delete are generally available |
| Unity Catalog metric views, mirrored Unity Catalog, Direct Lake | Product features. Check the current documentation for status and limits |
| Contract, verifier, evidence record, controlled endpoint | **Custom code**, in this repository |
| Key Vault signing, Power BI row-level security, Purview | **Not tested** |

## When to publish, qualify or withhold

- **Publish** when the definition, period, release and scope match, and an independent calculation agrees on both the count and the customers.
- **Qualify** when the number is verified but the explanation is not. Say both.
- **Withhold** when engines disagree, the data version is gone or the reader is not authorized. Say why.

If you want to start small, go in this order:

1. Write the contract for one contested metric. This is the cheapest step and gave the biggest improvement here.
2. Materialise the governed cohort as a table that both platforms can read.
3. Point every agent at the governed measure, and only that.
4. Return a release ID with every result.
5. Have someone else write a second calculation, and compare customer IDs, not just rates.
6. Then add signing and an endpoint that is allowed to say "I can't confirm that".

Next, I would like to try a second metric, policy-aware routing between platforms, and formal equivalence checks for simple SQL and DAX expressions.

AI agents are getting very good at producing an answer. The harder and more valuable skill is showing that the answer is right, and declining when it cannot be shown.

> **One question. Multiple AI agents. One governed business definition. One independently verified numerical answer.**

---

*Synthetic data. Results come from one environment in December 2026 and are not a product benchmark. Product names and icons belong to their owners. To reproduce the lab, start with the [README](../README.md).*


