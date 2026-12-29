# Lab Guide: Proof-Carrying Analytics

**One question. Multiple AI agents. One governed business definition. One independently verified numerical answer.**

A hands-on lab that gives Databricks Genie, a Fabric data agent, Power BI and a custom AI agent one shared churn definition, and checks the result independently.

**[Read the article](Proof-Carrying-Analytics-Blueprint.md)**. `README.md` is a copy of it, so the article is the landing page.

![Architecture](docs/diagrams/3-act-architecture-diagram.svg)

## Example results

These numbers show the effect of a shared definition on synthetic data. They are **not** a product comparison: the "before" setup deliberately leaves out the definition and the guidance that both vendors recommend.

| Example question, 10 runs per interface | Definition not provided | Definition applied |
|---|---:|---:|
| Databricks Genie | 0/10 rates matched the contract | 10/10 |
| Fabric Data Agent | 0/10 | 7/10, then 10/10 after one added instruction |
| Power BI semantic model | 0/10 | 10/10 |
| Custom AI agent | 0/10 | 10/10 |

The other three "applied" answers were correct by plan but left out the regional total. Charts per interface are in [results/charts/](results/charts). Timings there come from one small shared warehouse with parallel load, so do not read them as product performance.

In a wider test of a simpler test agent (100 questions, 1,500 runs), 94% of runs matched the reference with the contract and verifier, and 6% matched with SQL access but no definition.

All data is synthetic.

## Run the tests without any cloud account

```powershell
pip install -r requirements.txt
python data/generate.py            # fixed seed, about 2.3 million rows
python bench/build_reference.py    # independent answers from event history
python -m pytest tests
```

## Run the full lab

You need:

- an Azure Databricks workspace with Unity Catalog, serverless SQL and Genie
- a Fabric capacity (F2 or larger) with data agents enabled, and a workspace where you are a contributor
- catalog storage that Fabric can reach, and external data access enabled on the metastore
- a Fabric connection to the Databricks workspace. Its identity needs `EXTERNAL USE SCHEMA` on both schemas
- an Azure OpenAI deployment you can call with your Entra identity
- Python 3.11, the Azure CLI (`az login`) and ODBC Driver 18 for SQL Server

Copy `config.example.json` to `config.local.json` and fill it in. An empty `warehouse_id` creates a 2X-Small warehouse. The scripts add the other item IDs as they deploy.

```powershell
python deploy/deploy_databricks.py setup      # schemas, volume, upload
python deploy/deploy_databricks.py r0         # release R0
python deploy/deploy_fabric_mirror.py         # mirrored Unity Catalog
python deploy/deploy_databricks.py r1         # release R1: 100 late cancellations
python deploy/deploy_databricks.py signals    # evidence for "why"
python deploy/deploy_semantic_models.py       # governed, legacy and stale models
python deploy/deploy_agents.py                # two Genie agents, two Fabric agents

$env:PYTHONPATH = "src"
python -m pca.service "What was Western churn in Q3 2026, and why did it rise?"
```

Repeat the experiments:

```powershell
python bench/run_core.py core 10
python bench/run_core.py fabric_baseline_v2 10   # analyze.py reads these two Fabric files,
python bench/run_core.py fabric_v2 10            # so refresh them too
python bench/run_core.py paraphrase 20
python bench/run_personas.py          # creates two temporary service principals, then deletes them
python bench/run_failure_modes.py
python bench/run_benchmark.py 5 14    # 1,500 runs
python bench/analyze.py
python bench/sanitize.py              # remove tenant identifiers before you commit
```

`run_personas.py` needs permission to create and delete Entra app registrations, Databricks workspace admin rights, permission to manage the SQL warehouse, and the right to grant access in Unity Catalog.

## What is where

| Path | Contents |
|---|---|
| [contracts/](contracts) | The metric contract and the public key that validates the evidence |
| [src/pca/](src/pca) | Reference calculator, verifier, evidence signing, platform clients, controlled endpoint |
| [sql/](sql) | Databricks tables and metric view, and the independent Fabric T-SQL |
| [powerbi/](powerbi) | Semantic models in TMDL |
| [deploy/](deploy) | Deployment scripts and exported agent definitions |
| [bench/](bench) | Experiments, scoring and charts |
| [results/](results) | Raw run logs, evidence records and the summary. Tenant identifiers removed |
| [tests/](tests) | Hand-checked histories, property tests and verifier decisions |

After the results were saved, we tightened the verifier: `VERIFIED` now also requires matching customer-ID digests, not only matching counts. The saved signed records with engine results still pass under the new rule, except `evidence_r0.json`, which was created without digests and would now be `PARTIALLY VERIFIED`. The full fault suite, which needs an active Fabric capacity, has not been rerun since that change.

Two result files hold superseded runs on purpose. `core_runs.jsonl` includes the first Fabric baseline, whose source tree was misconfigured. `fabric_baseline_v2_runs.jsonl` replaces it. Records also keep `extracted_v1`, the first automatic reading of each answer, before the scoring prompt was corrected.

## Not covered

- Key Vault signing is included but untested. The lab used a local key.
- Power BI row-level security, Purview and cost in currency were not tested or measured.
- Revenue data, FastAPI hosting and OpenTelemetry tracing were left out.
- The custom endpoint takes the caller's regions as an input. Connect it to your identity system before any real use.
- One person wrote the SQL, the DAX and the reference. A second reviewer should repeat the work.

## Clean up

Drop the schemas `pca_lab`, `pca_gov` and `pca_sec`. Delete the `pca-lab-wh` warehouse, the two "Churn Lab" Genie agents and the Fabric items whose names start with `pca_`.

## Licence

Code is under the [MIT licence](LICENSE). Product icons belong to their owners and are used unmodified to identify the products: [Azure architecture icons](https://learn.microsoft.com/en-us/azure/architecture/icons/), Microsoft Fabric icons (`@fabric-msft/svg-icons`) and the Databricks logo.

