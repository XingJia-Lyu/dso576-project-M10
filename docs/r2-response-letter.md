**R2 - Comparing Full Costs over a Finite Project (R2.1)**

We have added an optional **Project total cost** section so users can compare
one-year and three-year RI strategies over a specified project length, alongside
On-Demand for the whole project. The calculation includes the full RI obligation,
including charges that remain payable after the project ends, and adds On-Demand
charges when a shorter RI expires before the project finishes. The existing
annualized views remain available, and the new comparison uses the selected
runtime, maximum commitment term and upfront-payment cap.

Evidence: [Pull request #9](https://github.com/XingJia-Lyu/dso576-project-M10/pull/9).
The implementation is in `src/project_cost.py` and `src/project_view.py`, with
regression and interface tests in `tests/test_project_cost.py`.

Reproduction test: run the app from PR #9, select `c6i.large`, set runtime to 100%,
maximum commitment to three years and the upfront cap to $856, then enable
**Compare a finite project** and enter 18 modeled months. The comparison shows
**$832.30** for one-year All Upfront plus six months of On-Demand, **$856.00** for
the full three-year All Upfront obligation, and **$1,116.90** for On-Demand
throughout. It identifies the one-year All Upfront strategy as the lowest modeled
total among the displayed alternatives.

Local verification returned **92 passed, 1 skipped**. The skipped integration check
requires the optional full raw AWS CSV. Tests also protect shorter project horizons,
zero and partial runtime, budget/term filtering, and the rule that RI obligations
must not be prorated away when a project finishes early.
