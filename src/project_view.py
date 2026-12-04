"""Optional finite-project comparison, separate from the annualized views."""
import pandas as pd
import streamlit as st

from src.project_cost import calculate_project_costs
from src.views import percent, usd


def render_project_comparison(results, utilization, max_years, max_upfront):
    st.divider()
    st.subheader("Project total cost")
    if not st.checkbox("Compare a finite project", key="compare_project_cost"):
        return
    months = st.number_input("Project length (modeled months)", min_value=1,
                             value=18, step=1, key="project_months")
    try:
        costs = calculate_project_costs(results, months, utilization, max_years, max_upfront)
    except ValueError as exc:
        st.error(f"Project comparison unavailable: {exc}")
        return
    row = results.iloc[0]
    st.caption(f"{row.instance_type} · {months} modeled months · "
               f"{percent(utilization)} runtime while the project exists · "
               f"AWS price snapshot {row.price_list_version}")
    st.caption("A modeled month is 730 hours (8,760 / 12). Full RI charges are included, "
               "even after the project ends. Each RI strategy buys one reservation at "
               "project start; after it expires, remaining demand uses On-Demand, with no renewal.")
    st.caption("Uses the maximum term and upfront cap above. Assumes uncovered usage, "
               "constant snapshot prices throughout the project, and no reuse or resale. "
               "These totals exclude private discounts and financing costs; they are not a payment schedule.")
    ordered = costs.sort_values("total_cost_usd", kind="stable")
    display = pd.DataFrame([{
        "Strategy": r.strategy,
        "Upfront (USD)": usd(r.ri_upfront_usd),
        "Full RI obligation (USD)": usd(r.full_ri_cost_usd),
        "On-Demand charges (USD)": usd(r.on_demand_cost_usd),
        "Project total (USD)": usd(r.total_cost_usd),
    } for r in ordered.itertuples()])
    st.dataframe(display, hide_index=True, width="stretch", column_config={
        "Strategy": st.column_config.TextColumn("Strategy", width="large"),
        "Upfront (USD)": st.column_config.TextColumn(
            "Upfront ($)", help="Already included in the full RI obligation; do not add it again."),
        "Full RI obligation (USD)": st.column_config.TextColumn(
            "Full RI ($)", help="Upfront plus every recurring charge over the purchased RI's full term."),
        "On-Demand charges (USD)": st.column_config.TextColumn(
            "On-Demand ($)", help="The whole project for On-Demand only; the remainder after RI expiry otherwise."),
        "Project total (USD)": st.column_config.TextColumn(
            "Project total ($)", help="Full RI obligation plus On-Demand charges, including obligations after project end."),
    })
    minimum = costs.total_cost_usd.min()
    labels = "; ".join(costs.loc[costs.total_cost_usd.eq(minimum), "strategy"])
    st.info(f"Lowest modeled project total among displayed strategies: {labels} ({usd(minimum)}). "
            "This compares one RI purchase plus any On-Demand remainder with On-Demand only; "
            "it does not optimize renewals or other AWS products. Validate project duration, "
            "existing coverage and actual prices before taking the scenario to internal review.")
