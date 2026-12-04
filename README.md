# Retro Client Data Intake & Reconciliation

[![ci](https://github.com/KushPatel29/retro-client-data-intake/actions/workflows/ci.yml/badge.svg)](https://github.com/KushPatel29/retro-client-data-intake/actions/workflows/ci.yml)
[![keep-app-awake](https://github.com/KushPatel29/retro-client-data-intake/actions/workflows/keep-awake.yml/badge.svg)](https://github.com/KushPatel29/retro-client-data-intake/actions/workflows/keep-awake.yml)

**Live app: [retro-intake-kp.streamlit.app](https://retro-intake-kp.streamlit.app/)** · **Power BI report: [powerbi/](powerbi/)**

A working model of the monthly client-data process at a life retrocession reinsurer: take in
policy-level files from ceding companies, map every client's own layout to one standard format,
check the data, reconcile it to the client's control totals and to last month, hold back what is
wrong, load what is right, and tell each client exactly what to fix.

> **All data is synthetic and every client, treaty and person is fictional.** The generator plants
> 156 known problems across 30 types, and the tests prove the pipeline catches every one of them
> with no false alarms on clean data.

## In 30 seconds

- **The job:** client files arrive every month in four different layouts. Each must be logged, mapped, checked,
  reconciled and either loaded or held, and the client told exactly what to fix.
- **The proof:** 156 problems are planted in the synthetic files on purpose. All 156 are caught, with 0 false
  alarms and 0 critical records reaching production.
- **The tools:** Python and SQL (DuckDB, with a SQL Server version), a 20-page Streamlit app, a six-page Power BI
  report, PowerShell intake, an Azure Data Factory template, and AI helpers that never decide what loads.

**Where to start**

| You are | Start here |
| --- | --- |
| A hiring manager | The [live app](https://retro-intake-kp.streamlit.app/): **Leadership briefing**, then turn on *Walk-through mode* |
| A data or BI lead | [The rules](#the-rules), the **Validation rules** and **Testing and UAT** pages, and the [Power BI report](powerbi/) |
| Running it yourself | [Run it](#run-it) |

Every page in the app has a **How to read this page** panel, and the sidebar has a searchable **Glossary** of the
reinsurance and data terms.

## The Streamlit app

`streamlit run app/streamlit_app.py` opens a 20-page app that walks through the whole job, top to bottom:

| Section | Page | What you can do |
| --- | --- | --- |
| Start here | Leadership briefing | The five-minute version: the problem, proof the control works, what it kept out of production, where risk is concentrated, time saved, how AI is kept safe, and questions to discuss; download as a one-page brief |
| | 90-day roll-out plan | How the controls would be brought into a working team: first 90 days, who owns what (RACI), success measures, working principles, roll-out risks |
| Overview | Control room | Click any file on the board of every client, month and file type; read an AI briefing per client |
| | Executive summary | One page for leadership: month KPIs vs last month, ceded exposure not yet loaded, decisions needed, risk register, narrative, download |
| | Role coverage | Every responsibility in the job posting, linked to the page that does it |
| Monthly run | 1. Intake and file tracking | Arrival timeline vs due dates, file register, duplicates by hash; **upload a client file** and watch it get hashed, matched, parsed and checked against its controls |
| | 2. Mapping and onboarding | Raw layout next to the standard format; **onboard a new client with the AI mapping assistant**; generated client data specification and treaty register |
| | 3. Validation rules | Rule catalogue with SQL; **rule workbench** to draft and run a new rule (read-only) and see its query plan |
| | 4. Reconciliation | Control totals, inforce roll-forward waterfall, every premium against the treaty rate, claims against ceded amount |
| | 5. Exceptions and root cause | Pareto, client heatmap, recurring issues, a policy's full history, AI triage, case tracker |
| | 6. Client follow-up | Drafted email per client and month, four tones (or Claude), edit, download with the Excel report |
| | 7. Gate and load | **What-if sliders** for the hold limit; see which files would change decision; data lineage |
| Reporting | Quality scorecards | Score heatmap and trend, what drives each score, loaded portfolio, the Power BI report's data and measures |
| | Trends and anomalies | Month-over-month movement flags per client (volume, face, lapse rate, mix, premium) with the question to ask, largest exposures |
| GenAI assistants | Ask the data | Plain-English questions become SQL you can see and edit, run under guardrails |
| | Ask the runbook | Retrieval-augmented answers from the runbook and rule catalogue, with citations |
| Platform | Architecture and Azure roadmap | Target architecture on SQL Server, ADF/Fabric, Power BI and Azure OpenAI; ADF pipeline template; T-SQL; security; phased rollout |
| | Automation | Measured time per pipeline step, manual vs automated, time-saved calculator with your own assumptions |
| Controls | Testing and UAT | Planted vs caught by check, **AI evaluation** on labelled test sets, run the test suite, change-impact comparison, UAT sign-off |
| | Data governance | Data dictionary with classification, audit trail to the file hash, AI use register, **AI audit log**, controls |

The sidebar regenerates the whole quarter with any seed and three defect profiles (baseline, heavy, clean), and every page
updates. Each run is scored against its answer key.

### GenAI, with guardrails

Every AI feature works offline with a transparent method, and switches to Claude when `ANTHROPIC_API_KEY` is set in
the app's secrets (model set by `RETRO_AI_MODEL`):

| Feature | Offline method | With Claude |
| --- | --- | --- |
| Mapping assistant | Profiles each column (name similarity, date formats, code sets, magnitudes) and scores it against each standard field | Reviews the proposed mapping |
| Ask the data | Keyword intent parser for clients, months, files, severities and topics | Writes the SQL from the schema |
| Ask the runbook | BM25 retrieval, answer built from the matching sentences with citations | Writes the answer from the retrieved passages only |
| Exception triage | Concentration analysis plus a knowledge base of likely causes | Root-cause write-up |
| Follow-up tone | Template rewrites | Rewrite that must keep every fact |

Measured accuracy (Testing and UAT page, re-run every time): mapping assistant 60/60 fields across five layouts, one never seen before; ask the data 10/10 on a labelled question set; runbook search finds the right section first for 10 of 12 questions and in the top three for 12 of 12.

Guardrails: AI output is always shown to a person first; every AI action goes to an audit log; generated SQL runs on a read-only connection with external
access off, one SELECT only and a 500-row limit (`safesql.py`, tested); only table and column names are sent to the model,
never client records; AI never decides what loads.

### Deploy on Streamlit Community Cloud

Push the repo to GitHub, create an app at share.streamlit.io pointing at `app/streamlit_app.py`, and it installs from
`requirements.txt`. The first page load builds the synthetic quarter (about 6 seconds). To turn on the Claude features,
add `ANTHROPIC_API_KEY` under the app's Secrets.

## The Power BI report

[`powerbi/`](powerbi/) holds a six-page Power BI project (PBIP: TMDL model, PBIR report), plus a guide page, on the same data: overview,
file intake, exceptions and root cause, a drill-through exception detail page, portfolio and roll-forward, and
controls and testing. Star schema of 15 tables and 20 relationships, over 100 DAX measures, KPI tiles drawn as SVG by
DAX, text and colours that follow the filters. It is generated by `powerbi/build_pbip.py`, checked in CI against
Microsoft's JSON schemas, the model and the run's own figures, and checked by hand in Power BI Desktop.
See [powerbi/README.md](powerbi/README.md) to open it.

![Power BI overview page](docs/powerbi/1-overview.jpg)

## What one run does

```mermaid
flowchart LR
    A[Client files arrive<br/>4 layouts: CSV, pipe, Excel, fixed-width] --> B[Intake<br/>hash, register, archive<br/>late / missing / duplicate]
    B --> C[Map to standard<br/>columns, dates, codes, units<br/>layout-change check]
    C --> D[Control totals<br/>record count and amount<br/>vs client trailer]
    D --> E[23 SQL rules<br/>inforce, billing, claims,<br/>month-over-month roll-forward]
    E --> F{Gate}
    F -- GO --> G[Load clean rows<br/>to production]
    F -- HOLD --> H[Nothing loaded<br/>client resends]
    E --> I[Exception report per client<br/>Excel + follow-up email draft]
    G --> J[Scorecard, roll-forward,<br/>Power BI extracts, dashboard]
```

| Step | What happens | Code |
| --- | --- | --- |
| Intake | Every arriving file gets a SHA-256 hash and a row in the file register. Resent copies are rejected by hash, late files are flagged against the due date (10th of the next month), and expected files that never came are listed. Files are archived by client and month. | `intake.py`, `scripts/Invoke-FileIntake.ps1` |
| Mapping | One YAML entry per client maps its columns, date format, codes (sex 1/2 vs M/F, status IF/LA/DC...) and units (face in thousands, premium in cents) to the standard format. Unknown codes and unreadable dates are kept raw, never guessed. A renamed or missing column stops the file. | `mapping.py`, `config/clients.yaml` |
| Controls | Record count and amount total are compared with the client's trailer row, control file or control sheet. | `pipeline.py` |
| Rules | 23 set-based SQL rules in a catalogue: completeness, validity, uniqueness, consistency, cross-file reconciliation (billing and claims vs inforce, premium vs treaty rate) and roll-forward against last month. | `config/rules.yaml`, `validate.py` |
| Gate | A file is **held** if a file-level control fails, or if more than 2% of its rows fail a critical rule. Otherwise it **goes**, and only the failing rows are held back. | `validate.py` |
| Load | Clean rows from GO files go to production tables, tagged with the load batch. Tests prove rows loaded + rows held back = rows received. | `validate.py` |
| Outputs | Excel exception report and follow-up email draft per client and month, a client scorecard, the inforce roll-forward, recurring issues, Power BI CSV extracts and the dashboard data. | `report.py` |

## Results from the synthetic run (Oct 15, 2026 control run, Jul–Sep 2026 data)

| Measure | Value |
| --- | --- |
| Files registered | 36 (+1 expected file never received) |
| Decisions | 31 GO, 4 HOLD, 1 rejected duplicate |
| Rows received | 66,848 |
| Rows loaded to production | 54,702 |
| Rows held back for correction | 119 |
| Checks | 31 (23 SQL rules + 8 file-level checks) |
| Planted problems caught | 156 of 156, 0 false alarms (also tested on other seeds, a heavy profile with 432 problems, and a clean profile) |

The four held files, and why:

| File | Reason |
| --- | --- |
| `HRL_billing_202608.txt` | Control file says 4,041 records, file has 4,038 |
| `Kestrel_inforce_202609.xlsx` | Face amount total is 12,345.67 off the control sheet |
| `HRL_inforce_202609.txt` | Client renamed `TobaccoCd` to `TobaccoUse` without notice |
| `AMR_inforce_202609.dat` | 2.4% of rows have the wrong currency (limit 2%) |

## The rules

| Area | Rules |
| --- | --- |
| File | Count vs control, total vs control, layout changed, file missing, sent twice, late, extra column, no control |
| Inforce | Required field missing, duplicate policy/life, unreadable date, DOB after issue, issue age vs DOB, face ≤ 0, above jumbo limit, retro share outside 0–100%, unknown code, issue age outside treaty, wrong currency |
| Billing | Policy not in inforce, negative premium not a reversal, premium on terminated policy, duplicate line, premium more than 25% off the treaty rate |
| Claims | Policy never reported, event before issue date, claim above ceded amount, claim on a policy still active |
| Roll-forward | Active last month but missing with no termination, face changed by over 50%, new this month but issued long ago |

Adding a rule is one entry in `config/rules.yaml`: a SQL query that returns the failing rows. Adding a
client is one entry in `config/clients.yaml`.

## Run it

```bash
pip install -e ".[dev]"
python -m retro_intake.pipeline --generate   # build the synthetic inbox, then run everything
python -m pytest -q                          # 385 tests (39 engine, 22 app pages, 324 Power BI checks)
streamlit run app/streamlit_app.py           # the app
```

PowerShell intake on Windows or PowerShell 7:

```powershell
./scripts/Invoke-FileIntake.ps1 -Inbox ./data/inbox -Archive ./data/archive_ps -Register ./output/file_register_ps.csv -WhatIf
Invoke-Pester ./tests/Intake.Tests.ps1 -Output Detailed
```

GitHub Actions runs lint (ruff), a dependency vulnerability audit (pip-audit), the Python tests and the Pester tests on
every push. A second workflow opens the live app every hour, wakes it if it is asleep, and fails if it shows an error.

## Repository

```
config/clients.yaml        client layouts, codes, units, treaty limits and rate basis
config/rules.yaml          the rule catalogue (SQL)
src/retro_intake/          generate, intake, mapping, validate, report, pipeline,
                           ai (GenAI helpers), aieval (AI evaluation), safesql (guardrails),
                           onboarding, spec (client data specification), evaluate
app/                       Streamlit app: streamlit_app.py, core.py, views/ (20 pages)
adf/                       Azure Data Factory pipeline template (not deployed)
docs/runbook.md            sample team runbook (searched by Ask the runbook)
scripts/                   Invoke-FileIntake.ps1 (PowerShell intake)
powerbi/                   Power BI project (RetroIntake.pbip), its data, and build_pbip.py that generates it
sql/tsql/                  SQL Server version: tables, dq.usp_RegisterFile, dq.usp_ValidateInforce, dq.usp_GateAndPromote
tests/                     pytest (pipeline, mapping, AI, guardrails, scenarios, every app page, Power BI) and Pester
output/                    created by a run: warehouse.duckdb, exception_reports/, client_followups/, powerbi/
```

## Notes and limits

- The engine is DuckDB so the whole thing runs anywhere with `pip install`. `sql/tsql/` holds the
  SQL Server version of the tables and the main procedures (validation, gate and load, with
  transactions and TRY/CATCH). Those scripts are not run by CI.
- The treaty rate basis is a simple synthetic yearly renewable term formula, used only to test the
  "premium vs treaty rate" check.
- Real client data would need encryption at rest, access controls and a retention schedule; the
  archive folder here only shows the structure.
