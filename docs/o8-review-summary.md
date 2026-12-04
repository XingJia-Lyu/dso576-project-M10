# O8 - Downloadable internal-review summary

Status: implemented and tested on the `o8-review-summary` branch, based on main `066fceff8b4af0ce89f3bb309a9ed997e275fb5c`. Integration and deployment are separate steps. The R5 branch/PR #3 is independent and must also be merged for the final source audit.

## What changed and where

- UI: after selecting an instance, find **Download review summary (CSV)** under **Plan within your constraints**, below the maximum-term and upfront-budget controls. No download is shown before an instance is selected.
- `src/review_summary.py`: formats the same calculated results the screen receives; does not recalculate prices, costs, savings or thresholds. Reuses the app's eligibility and display rules. Returns UTF-8-with-BOM CSV bytes without writing files or mutating inputs.
- `src/decision_view.py`: passes current results/controls to the helper and exposes the bytes through Streamlit's download button. A failed handoff produces a plain error message.
- `tests/test_review_summary.py`: 14 new executed test cases, including an AppTest that inspects the actual media-storage payload referenced by the button URL and compares its amounts with the displayed tables.

The CSV contains **all available options for the selected instance**, with `Eligible under current limits` marking the shortlist. It records instance, fixed configuration, runtime, maximum term, exact upfront-budget input, price-list version/publication date, RI term/payment, upfront payment, recurring/effective rates, annualized RI and On-Demand costs, savings, break-even, comparison status and limitations. It follows the displayed one-year/three-year and payment ordering. No extra On-Demand row is invented: the matching baseline appears in each option's columns.

Money results use the same two-decimal display as the UI. Hourly rates keep their stored precision. Break-even uses the screen's precision, including extra digits near the entered runtime. Negative savings and thresholds above 100% are retained. Budget inputs keep any extra decimal places, so 437.999 cannot be mislabeled as 438.00 while excluding a $438 option. The file explains 8,760 modeled hours/year, one instance-equivalent, annualization and excluded internal cost information.

## Tests and observed results

Run from this branch's repository root:

```text
uv run python -m pytest tests/test_review_summary.py -q
uv run python -m pytest -rs -q
```

Observed on December 3, 2026 using the repository's existing frozen environment:

```text
O8 tests: 14 passed in 1.48s
Full suite: 82 passed, 1 skipped in 2.65s
```

The skip is the existing `test_full_snapshot_independent_reconciliation`, which expects the optional unversioned `data/raw/ec2_us-east-1.csv`. No new skip was added. This O8 branch starts from main and does not contain R5's 22 additional tests; do not present 82 as the combined final-suite count.

Coverage includes hand-checkable synthetic amounts, inclusive budget boundaries, exact sub-cent budget inputs, full comparison versus shortlist flags, no eligible option, negative savings, break-even above 100%, invalid runtime, missing/mixed/duplicate results, input immutability, and actual prepared-price coverage across all 54 options at 0% and 100% runtime.

The UI test changes c6i.16xlarge from 80% to 50%, then sets one year/$0 and switches to c6i.large. It checks the served file bytes, filename, snapshot, inputs, eligibility and table equality. For the one-year No Upfront option, it confirms $3,300.07 savings at 80%, -$3,848.09 at 50%, and a 66.15% break-even. An example CSV generated from the actual local button payload is in `docs/o8-summary-example.csv`.

Development checks were written before implementation: initial collection failed because `src.review_summary` did not exist. A later regression test exposed budget metadata being rounded from 437.999 to 438.00; the formatter was corrected without changing that test. CSV exports use LF endings. The existing pricing model, raw-data preparation and private Module 13 homework were not changed.

## Integration checklist for the final owner

1. Merge O8 and the other required branches, including R5 PR #3 and the R1 budget-default fix. O8 adds an import and a download block after `eligible_options`; preserve R1's budget-state logic when merging `src/decision_view.py`.
2. Run the complete test suite on the combined final code. Regenerate and rerun R5's independent observations/check for that code. Neither a branch-local passing run nor an old observation file proves the merged final build.
3. If R2 introduces project-length inputs or main results, align the exported summary and its tests with that final model. This implementation exports the existing annualized comparison; it does not introduce a horizon model.
4. Deploy the merged version and download a CSV from the **final public live app**. Confirm selections and values; obtain final screenshots/video evidence there. The local AppTest is not evidence of a click on the deployed app.
5. Add O8 to the response letter and update validation's feature/design and Tests and hardening sections. Keep README, final video, live app and ZIP on the same code/data version. The complete final validation/response PDFs and video remain the final owner's responsibility.

## Response-letter material for O8

Implemented a CSV internal-review download under Plan within your constraints. It contains the current selections and price snapshot, all available options and their eligibility, upfront payments, annualized costs, savings, break-even and comparison status, with the public-price assumptions attached. The formatter reuses the calculated results instead of introducing a second cost model. Evidence: `src/review_summary.py`, `src/decision_view.py`, `tests/test_review_summary.py`, the README download instructions and the example CSV. Add the merged commit and final live screenshot after integration/deployment; do not claim this branch is already live.
