# R2: finite-project cost comparison

## Problem and resulting behavior

The MVP displays annualized RI costs, but Maya's decision concerns an 18-month
project. Annualized prices alone do not show the obligations created by a purchase
when the project and commitment have different lengths.

The optional **Project total cost** section adds a project-month input and compares
the full resulting cost of each eligible one-time RI purchase with On-Demand for
the entire project. It uses the same instance, runtime, term limit and upfront cap
as the controls above. If no RI meets those constraints, On-Demand remains visible.
The original annualized tables and sensitivity chart keep their existing behavior.

This implementation does not change R1's upfront-cap state handling or R4's
existing per-term summary. Their implementation files and existing tests are
unchanged. The project comparison uses the cap actually displayed above it.

## Calculation and limits

For `m` positive whole modeled months, runtime fraction `u`, On-Demand hourly
rate `p`, RI upfront charge `F`, RI recurring hourly charge `h`, and a purchased
RI term of `Y` years:

```text
project hours       = 730 * m
RI term hours       = 8,760 * Y
full RI obligation  = F + h * RI term hours
On-Demand remainder = p * u * max(project hours - RI term hours, 0)
RI strategy total   = full RI obligation + On-Demand remainder
On-Demand only      = p * u * project hours
```

The total includes every RI charge even if the workload ends before the contract.
The upfront column is a component of the full obligation, not an additional charge
to add to the total. Runtime affects demand during the project and On-Demand
charges; it never prorates RI obligations. Calculations use Decimal precision 28;
rounding to cents occurs for display only.

Each strategy buys one RI at the start and switches to On-Demand when it expires.
No renewal, reuse, resale, existing coverage, private discounts, changing future
prices or financing costs are modeled. The minimum is among these displayed
strategies, not an exhaustive procurement optimum or a purchase approval.
Modeled months are equal 730-hour units, not calendar months or actual invoices.

## Reproduce Maya's acceptance case

From the repository folder:

```text
uv run streamlit run dashboard.py
```

1. Select `c6i.large` and set expected billable runtime to `100`.
2. Set maximum commitment to `3` years and maximum upfront payment to `856` USD.
3. Enable **Compare a finite project**, then enter `18` modeled months.
4. Inspect **Project total cost** and its lowest-total sentence.

At the included snapshot `20261015191316`:

| Strategy | Full RI obligation | On-Demand charges | Total |
|---|---:|---:|---:|
| One-year All Upfront, then On-Demand | $460.00 | $372.30 | $832.30 |
| Three-year All Upfront | $856.00 | $0.00 | $856.00 |
| On-Demand throughout | $0.00 | $1,116.90 | $1,116.90 |

Set the project to six months: the three-year All Upfront obligation remains $856.
Set runtime to zero: On-Demand becomes zero while RI obligations remain payable.
Limit the term to one year and upfront to zero: only the one-year No Upfront RI
and the all-On-Demand baseline remain in the project comparison.

## Automated verification

```text
uv run python -m pytest -q tests/test_project_cost.py
uv run python -m pytest -q
```

Before implementation, the Maya calculation and app-acceptance tests both failed:
the calculation module and project-comparison control did not exist.
After implementation, the new module's run returned `24 passed in 4.10s`.
The full suite returned `92 passed, 1 skipped in 8.02s`.

Before the December 4 GitHub submission, the complete suite was rerun and returned
`92 passed, 1 skipped in 12.38s`. The first upload-check attempt could not access
the machine's old pytest temporary directory. Using a fresh temporary directory
inside the workspace resolved those setup errors without changing code or tests.

The new tests cover Maya's exact totals and the selected minimum; shorter, equal
and longer horizons; all upfront and recurring obligations; zero and partial
runtime; term/budget constraints; an empty RI shortlist; invalid horizons/runtime;
mixed price baselines; and Streamlit control updates and displayed values.
Existing tests were not modified.

The skipped test requires `data/raw/ec2_us-east-1.csv`, which is absent here.
These checks do not independently verify AWS's raw-file preparation pipeline,
actual billing, actual workload demand or account-specific coverage.

In isolated temporary copies, deliberately prorating away unused RI obligations
and deliberately dropping On-Demand remainder charges each made the Maya
acceptance test fail with an assertion. The actual implementation was not mutated.

## Local browser verification

Headless Chrome exercised the actual local Streamlit server, not just AppTest:

| Selection | Displayed lowest project total |
|---|---|
| 18 months, 100% runtime, all options eligible | One-year All Upfront plus On-Demand: $832.30 |
| Six months, 100% runtime | On-Demand only: $372.30 |
| 18 months, 50% runtime | On-Demand only: $558.45 |
| 18 months, 100% runtime, one-year limit and $0 upfront cap | One-year No Upfront plus On-Demand: $864.87 |

The automation initially failed to select a populated commitment-term control and
encountered duplicate old/new elements during Streamlit rerenders. Keyboard
navigation and waiting on the updated summary corrected the automation; no
product changes were needed. The final browser run completed all four checks.
The Maya and constrained tables were also visually inspected.

The image below is a **local build** capture; it does not establish that the public
Streamlit deployment has changed.

![Local project comparison: Maya's 18 months at 100% runtime](r2-project-maya.png)

## Integration status

Implemented on `fix/r2-project-horizon`, based on team main `066fcef`.
Submitted as [pull request #9](https://github.com/XingJia-Lyu/dso576-project-M10/pull/9)
from this branch into `main`, following the team's R1/R3/R4/R5 workflow. The feature
implementation commit is `e9ff0d3`. The R2 response-letter section is in
[`r2-response-letter.md`](r2-response-letter.md).
Verification above applies to this branch's local build; public deployment has
not been verified.
The existing `validation.md`, `validation.pdf`, screenshots and video document
the MVP and have not been replaced by this change. Their finite-project availability
statements and evidence need refreshing when the team integrates the final build.
Use the steps above on that deployed build before marking R2.1 complete in the
team's response letter. This note is local implementation evidence, not evidence
of deployment or a substitute for the final team's validation.
