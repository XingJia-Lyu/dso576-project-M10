# RI Commitment Explorer

RI Commitment Explorer is for FinOps, Engineering, Finance and Procurement teams deciding whether an AWS EC2 commitment is worth investigating for an engineering-approved workload. The decision matters because a Reserved Instance can reduce modeled compute cost, but its charges remain payable even when demand falls. The app makes the price, runtime and upfront-payment tradeoffs visible before a team validates its real usage, existing coverage and negotiated rates.

This single-page Streamlit tool compares On-Demand with one-year and three-year Standard Reserved Instances for one Linux C6i instance-equivalent in `us-east-1`. Select an engineering-approved instance type, then change expected billable runtime. Runtime is an editable assumption about hours needed, not CPU utilization.

For example, the October 15, 2026 snapshot lists c6i.large On-Demand at $0.085 per hour. At 80% billable runtime the annual baseline is $595.68 (8,760 × 0.80 × $0.085). At 60% it is $446.76.

## Live app and demo video

- [Open the live app](https://dso576-project-m10-dgvbvbjl9c4y23u6decrwc.streamlit.app/)
- [Watch the demo video](https://youtu.be/4lAqj91amKg)

## Start from a fresh clone

Install Python 3.11+ and [uv](https://docs.astral.sh/uv/), then run these commands from the cloned repository folder.

macOS (zsh):

```zsh
uv run streamlit run dashboard.py
```

Windows (PowerShell):

```powershell
uv run streamlit run dashboard.py
```

No environment activation is needed. Stop the server with Ctrl+C. To run tests, use `uv run python -m pytest` on either system.

## Compare a finite project

Below the runtime sensitivity chart, enable **Compare a finite project** under
**Project total cost** and enter a positive whole number of modeled months.
The comparison uses the selected instance, runtime, maximum term and upfront cap.
Each modeled month is 730 hours. It compares On-Demand throughout with one eligible
RI bought at project start followed by On-Demand if the project outlasts that RI.
The full RI obligation stays in the total even if the project finishes early;
runtime reduces On-Demand charges, not RI charges. Upfront is included in the full
RI obligation and must not be added twice.

For Maya's case, select `c6i.large`, 100% runtime, a three-year maximum commitment
and an $856 upfront cap, then enter 18 months. At the included snapshot prices,
one-year All Upfront plus six months On-Demand totals **$832.30**, three-year All
Upfront totals **$856.00**, and On-Demand throughout totals **$1,116.90**.

This is a limited strategy comparison with constant future snapshot prices and
uncovered usage. It assumes no renewal, reuse or resale and excludes private
discounts and financing costs. It does not optimize every possible purchasing
strategy. Verify project duration, coverage and actual prices before internal review.
See [R2 implementation and checks](docs/r2-project-horizon.md) for reproducible checks
and the status of local versus live verification.

The committed price-options Parquet is sufficient to run the app. No AWS account, credentials, raw download, or preparation is needed at startup. For hosting, use `dashboard.py` as the entry point and install the dependencies in `pyproject.toml` with uv. Set `RI_PRICES_PATH` to override the default `data/processed/c6i_price_options.parquet`.

## Prepare or refresh

```bash
uv run python -m src.prepare_data
uv run python -m src.prepare_data --raw-path /path/to/ec2_us-east-1.csv
uv run python -m src.prepare_data --refresh
uv run pytest
```

Preparation searches the explicit path first, then `../dataset_aws-price-list/data/ec2_us-east-1.csv`, then `data/raw/ec2_us-east-1.csv`, and otherwise downloads the full regional AWS file. Paths are resolved from the project root. An explicit path must exist. The dataset repo's random samples are never used.

`--refresh` downloads the regional snapshot to `data/raw/ec2_us-east-1.csv` and uses it for that run. It cannot be combined with `--raw-path`. Neither the sibling dataset nor explicit input files are overwritten. Raw files and local environments are gitignored.

Preparation validates metadata/schema, filters rate components, pairs RI charges, and validates the final handoff before publishing. Failed runs exit nonzero, preserve published outputs, and write `data/processed/failed_report.json`. Successful runs remove a stale failure report. Files are staged and replaced atomically one at a time, with rollback on write exceptions; stop preparation before restarting an app to avoid observing a multi-file publication in progress. The runtime app reads only the final Parquet.

The checked-in snapshot has 54 options across nine instances, sourced from AWS publication 2026-10-15T19:13:16Z, version 20261015191316. These are published snapshot prices, not live prices.

The live app uses the complete processed table for its deliberately narrow scope: all 54 combinations of nine C6i instance types, two commitment terms and three payment options that passed the project's filters. It does not load the full AWS EC2 price catalog at runtime. Other regions, instance families, operating systems, tenancy choices and purchase models are left out, so the app's comparisons and minimums apply only inside this fixed scope; removing those records does not change the displayed values for the retained C6i options.

## Main files

- `src/filter_rates.py`: fixed product scope, normalization, and invalid component records.
- `src/scenario.py`: one definition of financial measures, with Decimal precision 28.
- `src/project_cost.py`: full obligations and On-Demand remainder for a finite project.
- `src/project_view.py`: optional project-total comparison using the existing constraints.
- `src/pair_rates.py`: component pairing, On-Demand matching, ambiguity exclusions, reconciliation.
- `src/prepare_data.py`: source lookup, raw I/O, staging, publication, and reports.
- `src/load_data.py`: runtime Parquet contract validation without Streamlit.
- `src/views.py`: display formatting, handoff validation, separate term tables.
- `dashboard.py`: shared instance/runtime controls, cache keyed by path/mtime/size, view orchestration.
- `tests/`: financial fixtures, synthetic data failures, source handling, loader/view contracts, and Streamlit interactions.
- `data/processed/filtering_report.json` and `validation_report.json`: source identity, actual counts, provenance, and findings.

Preparation also writes `c6i_filtered_rate_components.parquet`. It is a generated intermediate, gitignored because the app does not read it; the final price table and both reports are committed.

## Download a review summary (O8)

Select an instance and set expected billable runtime. Under **Plan within your constraints**, choose the maximum commitment and upfront budget, then click **Download review summary (CSV)**. The Excel-compatible CSV includes the current controls, AWS version/publication date, configuration, full-precision hourly rates, and every available option for that instance. Dollar amounts and break-even percentages follow the comparison tables. **Eligible under current limits** identifies the current shortlist; excluded options remain visible for context.

The file retains negative savings, break-even values above 100%, and the model assumptions. It is a public-price scenario for one instance-equivalent, not an actual company bill or realized savings. Input changes regenerate the download. No extra dependency or raw-data download is needed.

To run the O8 tests: `uv run python -m pytest tests/test_review_summary.py -q`. See [the O8 handoff](docs/o8-review-summary.md) for evidence and final integration steps.

## Interpretation

RI charges are payable regardless of runtime. Annualized cost allocates the full commitment across its term; it is not a payment schedule. Upfront charges stay separate. Negative savings mean a modeled cost increase. Break-even can exceed 100% and is never clamped.

The model uses 8,760 hours per year, constant rates and runtime, and no time-value-of-money adjustment. It excludes private discounts, credits, actual usage, existing commitments, capital costs, workload changes, resale/exchange proceeds, storage, network, taxes, and other service charges. Annualization does not make one-year and three-year commitment risks equivalent.

The next action is to investigate expected runtime, commitments, and negotiated prices with internal data before a purchasing decision. The app does not establish Riot's actual costs or select an instance for performance.

## Enhanced version

Added maximum commitment term and upfront-budget filters, a separate eligible
shortlist, lowest modeled cost explanations within each term, and an interactive
runtime sensitivity chart. Dots show attainable break-even points; a dashed line
shows the entered runtime. Full original comparison tables remain above the
filtered analysis. No performance sizing or actual Riot usage is inferred.

Run with `uv run streamlit run dashboard.py`. Alternatively install
`python -m pip install -r requirements.txt`, then run
`python -m streamlit run dashboard.py`. Hosting entry point: `dashboard.py`.
The processed price snapshot is included. No AWS credentials are needed.

See `ENHANCEMENTS.md` for changes, validation scope, and verification status.

## Independent original-source verification (R5)

See [checks/README.md](checks/README.md) for the publisher's pinned raw-file URL, download receipt, rerun commands and recorded results. The standalone reference reconstructs all 54 options from the matching October CSV before comparing the app's prices, scenario results, constraint selections and sensitivity chart. The raw download is gitignored; the checker, observation collector and compact evidence reports are included. Validation Section 3 describes the source records and the comparison limits.
