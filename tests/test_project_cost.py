"""Finite-project acceptance cases, including commitments after demand ends."""
from decimal import Decimal as D
from pathlib import Path

import pandas as pd
from pandas.testing import assert_frame_equal
import pytest
from streamlit.testing.v1 import AppTest

from src.load_data import load_price_options
from src.scenario import calculate_scenario
from tests.test_scenario import prices


ROOT = Path(__file__).resolve().parents[1]


def project_costs(results, months=18, runtime=D(1), years=3, budget=D("100000")):
    from src.project_cost import calculate_project_costs
    return calculate_project_costs(results, months, runtime, years, budget)


def snapshot_results():
    table = load_price_options(ROOT / "data/processed/c6i_price_options.parquet")
    return calculate_scenario(table, "c6i.large", D(1))


def project_table(app):
    return next(item.value for item in app.dataframe
                if "Project total (USD)" in item.value.columns)


def test_maya_eighteen_month_totals_and_lowest_strategy():
    results = snapshot_results()
    before = results.copy(deep=True)
    costs = project_costs(results)
    od = costs.loc[costs.term_years.eq(0)].iloc[0]
    all_upfront = costs.loc[costs.purchase_option.eq("All Upfront")].set_index("term_years")
    assert len(costs) == 7
    assert od.total_cost_usd == D("1116.90")
    assert all_upfront.loc[1, "full_ri_cost_usd"] == D("460")
    assert all_upfront.loc[1, "on_demand_cost_usd"] == D("372.30")
    assert all_upfront.loc[1, "total_cost_usd"] == D("832.30")
    assert all_upfront.loc[3, "total_cost_usd"] == D("856")
    assert costs.loc[costs.total_cost_usd.idxmin(), "strategy"] == (
        "1-year All Upfront + On-Demand remainder"
    )
    assert_frame_equal(results, before)


@pytest.mark.parametrize("months,runtime,ri_cost,od_cost,total", [
    (6, "1", "1752", "0", "1752"),
    (12, "1", "1752", "0", "1752"),
    (18, "1", "1752", "876", "2628"),
    (18, ".5", "1752", "438", "2190"),
    (18, "0", "1752", "0", "1752"),
    (48, "1", "1752", "5256", "7008"),
])
def test_full_upfront_and_recurring_obligation_not_prorated(
    months, runtime, ri_cost, od_cost, total
):
    # One-year partial upfront: $876 paid now + $0.10 * 8,760 = $1,752.
    # OD is $0.20/hour only after that one purchased RI expires; no renewal.
    results = calculate_scenario(
        prices(h=".1", f="876", payment="Partial Upfront"), "c6i.large", D(runtime)
    )
    row = project_costs(results, months, D(runtime)).query("term_years == 1").iloc[0]
    assert row.full_ri_cost_usd == D(ri_cost)
    assert row.on_demand_cost_usd == D(od_cost)
    assert row.total_cost_usd == D(total)


def test_three_year_contract_expiry_and_ondemand_remainder():
    results = calculate_scenario(
        prices(years=3, h=".1", f="876", payment="Partial Upfront"), "c6i.large", D(1)
    )
    at_expiry = project_costs(results, 36).query("term_years == 3").iloc[0]
    after_expiry = project_costs(results, 48).query("term_years == 3").iloc[0]
    assert at_expiry.total_cost_usd == D("3504")
    assert at_expiry.on_demand_cost_usd == 0
    assert after_expiry.full_ri_cost_usd == D("3504")
    assert after_expiry.on_demand_cost_usd == D("1752")
    assert after_expiry.total_cost_usd == D("5256")


def test_constraints_and_ondemand_survive_an_empty_ri_shortlist():
    costs = project_costs(snapshot_results(), years=1, budget=D(0))
    assert len(costs) == 2
    assert set(costs.purchase_option) == {"On-Demand", "No Upfront"}
    results = calculate_scenario(prices(h="0", f="876", payment="All Upfront"),
                                 "c6i.large", D(1))
    costs = project_costs(results, budget=D(0))
    assert len(costs) == 1
    assert costs.iloc[0].strategy == "On-Demand only"
    assert costs.iloc[0].total_cost_usd == D("2628")


@pytest.mark.parametrize("months", [0, -1, "18.5", "NaN", "Infinity", "bad", True])
def test_invalid_project_months(months):
    with pytest.raises(ValueError, match="positive whole number"):
        project_costs(snapshot_results(), months)


@pytest.mark.parametrize("runtime", ["-.1", "1.01", "NaN", "Infinity"])
def test_invalid_project_runtime(runtime):
    with pytest.raises(ValueError, match="runtime"):
        project_costs(snapshot_results(), runtime=D(runtime))


def test_mixed_price_baselines_are_rejected():
    results = snapshot_results()
    results.loc[results.index[0], "on_demand_hourly_usd"] = D(".20")
    with pytest.raises(ValueError, match="same instance and price snapshot"):
        project_costs(results)


def test_app_project_comparison_reproduces_maya_and_updates_inputs():
    app = AppTest.from_file(str(ROOT / "dashboard.py")).run()
    app.selectbox(key="instance_type").select("c6i.large").run()
    assert not app.exception
    assert len(app.dataframe) == 3  # Optional section preserves the existing view.
    app.number_input(key="runtime_percent").set_value(100).run()
    app.checkbox(key="compare_project_cost").check().run()
    assert app.number_input(key="project_months").value == 18
    shown = project_table(app).set_index("Strategy")
    assert shown.loc["1-year All Upfront + On-Demand remainder", "Project total (USD)"] == "$832.30"
    assert shown.loc["3-year All Upfront", "Project total (USD)"] == "$856.00"
    assert shown.loc["On-Demand only", "Project total (USD)"] == "$1,116.90"
    assert any("Lowest modeled project total" in item.value and "$832.30" in item.value
               and "1-year All Upfront" in item.value for item in app.info)
    assert any("730 hours" in item.value and "after the project ends" in item.value
               for item in app.caption)

    app.number_input(key="project_months").set_value(6).run()
    shown = project_table(app).set_index("Strategy")
    assert shown.loc["3-year All Upfront", "Project total (USD)"] == "$856.00"
    assert shown.loc["On-Demand only", "Project total (USD)"] == "$372.30"
    app.number_input(key="project_months").set_value(18).run()
    app.number_input(key="runtime_percent").set_value(50).run()
    shown = project_table(app).set_index("Strategy")
    assert shown.loc["1-year All Upfront + On-Demand remainder", "Project total (USD)"] == "$646.15"
    assert shown.loc["3-year All Upfront", "Project total (USD)"] == "$856.00"
    assert shown.loc["On-Demand only", "Project total (USD)"] == "$558.45"
    assert not app.exception


def test_app_project_comparison_obeys_shared_constraints():
    app = AppTest.from_file(str(ROOT / "dashboard.py")).run()
    app.selectbox(key="instance_type").select("c6i.large").run()
    app.checkbox(key="compare_project_cost").check().run()
    app.selectbox(key="max_years").select(1).run()
    app.number_input(key="max_upfront").set_value(0).run()
    shown = project_table(app)
    assert len(shown) == 2
    assert set(shown.Strategy) == {"On-Demand only", "1-year No Upfront + On-Demand remainder"}
    assert not app.exception


def test_app_ondemand_project_total_when_no_ri_meets_budget(tmp_path, monkeypatch):
    path = tmp_path / "prices.parquet"
    prices(h="0", f="876", payment="All Upfront").to_parquet(path, index=False)
    monkeypatch.setenv("RI_PRICES_PATH", str(path))
    app = AppTest.from_file(str(ROOT / "dashboard.py")).run()
    app.selectbox(key="instance_type").select("c6i.large").run()
    app.number_input(key="max_upfront").set_value(0).run()
    app.checkbox(key="compare_project_cost").check().run()
    shown = project_table(app)
    assert len(shown) == 1 and shown.iloc[0].Strategy == "On-Demand only"
    assert shown.iloc[0]["Project total (USD)"] == "$2,102.40"
    assert not app.exception
