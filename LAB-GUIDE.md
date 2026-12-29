# Lab Guide: Proof-Carrying Analytics

**One question. Multiple AI agents. One governed business definition. One independently verified numerical answer.**

A hands-on lab that makes Databricks Genie, a Fabric data agent, Power BI and a custom AI agent give the same churn rate, and proves that the rate is right.

**[Read the article](Proof-Carrying-Analytics-Blueprint.md)**. `README.md` is a copy of it, so the article is the landing page.

![Architecture](docs/diagrams/3-act-architecture-diagram.svg)

## Results

| Same question, 10 runs per interface | Before | After the contract |
|---|---:|---:|
| Databricks Genie | 0/10 correct | 10/10 |
| Fabric data agent | 0/10 | 7/10, then 10/10 after one added instruction |
| Power BI semantic model | 0/10 | 10/10 |
| Custom AI agent | 0/10 | 10/10 |

The three governed misses left out the regional total. None gave a wrong number. In a wider benchmark (100 questions, 1,500 runs), the contract with verification was correct in 94% of runs, against 6% for an agent with SQL access and no contract. All 13 injected faults were detected. The article covers the limits of these numbers.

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
python bench/run_core.py paraphrase 20
python bench/run_personas.py          # creates two temporary service principals, then deletes them
python bench/run_failure_modes.py
python bench/run_benchmark.py 5 14    # 1,500 runs
python bench/analyze.py
python bench/sanitize.py              # remove tenant identifiers before you commit
```

`run_personas.py` needs permission to create app registrations.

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

Two result files hold superseded runs on purpose. `core_runs.jsonl` includes the first Fabric baseline, whose source tree was misconfigured. `fabric_baseline_v2_runs.jsonl` replaces it. Records also keep `extracted_v1`, the first automatic reading of each answer, before the scoring prompt was corrected.

## Not covered

- Key Vault signing is included but untested. The lab used a local key.
- Power BI row-level security, Purview and cost in currency were not tested or measured.
- Revenue data, FastAPI hosting and OpenTelemetry tracing were left out.
- One person wrote the SQL, the DAX and the reference. A second reviewer should repeat the work.

## Clean up

Drop the schemas `pca_lab`, `pca_gov` and `pca_sec`. Delete the `pca-lab-wh` warehouse, the two "Churn Lab" Genie agents and the Fabric items whose names start with `pca_`.

## Licence

Code is under the [MIT licence](LICENSE). Product icons belong to their owners and are used unmodified to identify the products: [Azure architecture icons](https://learn.microsoft.com/en-us/azure/architecture/icons/), Microsoft Fabric icons (`@fabric-msft/svg-icons`) and the Databricks logo.

