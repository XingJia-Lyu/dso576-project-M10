"""O8: portable review evidence must reflect the current screen and constraints."""
import csv
from decimal import Decimal as D
import io
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest
from streamlit.runtime.memory_media_file_storage import MemoryMediaFileStorage

from src.review_summary import build_review_summary

ROOT = Path(__file__).resolve().parents[1]


def results_fixture():
    # Invented, hand-checkable one-year options: OD .20/h at 80% = $1,401.60.
    common = dict(price_list_version="20261015191316", publication_date="2026-10-15T19:13:16Z",
                  instance_type="c6i.large", offering_class="standard",
                  on_demand_hourly_usd=D(".20"), on_demand_annual_cost_usd=D("1401.60"),
                  comparison_status="RI lower modeled cost")
    rows = []
    for years, payment, upfront, hourly, effective, annual, saving, threshold in [
        (1, "No Upfront", "0", ".12", ".12", "1051.20", "350.40", ".6"),
        (1, "Partial Upfront", "438", ".05", ".10", "876", "525.60", ".5"),
        (1, "All Upfront", "876", "0", ".10", "876", "525.60", ".5"),
        (3, "All Upfront", "2628", "0", ".10", "876", "525.60", ".5"),
    ]:
        rows.append(common | dict(term_years=years, purchase_option=payment,
                    ri_upfront_usd=D(upfront), ri_hourly_usd=D(hourly),
                    effective_ri_hourly_usd=D(effective), ri_annualized_cost_usd=D(annual),
                    annual_savings_vs_od_usd=D(saving), break_even_utilization=D(threshold)))
    return pd.DataFrame(rows)


def read_csv(payload):
    return list(csv.DictReader(io.StringIO(payload.decode("utf-8-sig"))))


def test_summary_contains_all_options_context_and_exact_budget_boundary():
    results = results_fixture()
    before = results.copy(deep=True)
    data = build_review_summary(results, D(".8"), 1, D("438"))
    assert isinstance(data, bytes)
    rows = read_csv(data)
    assert len(rows) == 4  # Full comparison, with explicit shortlist flags.
    assert all(r["Instance type"] == "c6i.large" for r in rows)
    assert all(r["Expected billable runtime (%)"] == "80" for r in rows)
    assert all(r["Maximum commitment (years)"] == "1" for r in rows)
    assert all(r["Maximum upfront payment (USD)"] == "438.00" for r in rows)
    assert all(r["AWS price-list version"] == "20261015191316" for r in rows)
    assert all(r["AWS publication date (UTC)"] == "2026-10-15T19:13:16Z" for r in rows)
    assert all(r["Region"] == "us-east-1" and r["Operating system"] == "Linux" for r in rows)
    assert [r["Eligible under current limits"] for r in rows] == ["Yes", "Yes", "No", "No"]
    no = rows[0]
    assert no["Annualized RI cost (USD/year)"] == "1051.20"
    assert no["On-Demand annual cost (USD/year)"] == "1401.60"
    assert no["Annual savings vs On-Demand (USD/year)"] == "350.40"
    assert no["Break-even runtime (%)"] == "60.00"
    assert "private discounts" in no["Model assumptions and limits"]
    pd.testing.assert_frame_equal(results, before)
    below = read_csv(build_review_summary(results, D(".8"), 1, D("437.99")))
    assert [r["Eligible under current limits"] for r in below] == ["Yes", "No", "No", "No"]


def test_budget_input_is_not_rounded_across_an_eligibility_boundary():
    rows = read_csv(build_review_summary(results_fixture(), D(".8"), 1, D("437.999")))
    assert all(r["Maximum upfront payment (USD)"] == "437.999" for r in rows)
    partial = next(r for r in rows if r["Payment option"] == "Partial Upfront")
    assert partial["Eligible under current limits"] == "No"


def test_no_eligible_options_still_exports_context_and_higher_costs():
    r = results_fixture().query("purchase_option == 'All Upfront'")
    rows = read_csv(build_review_summary(r, D(".8"), 1, D("0")))
    assert len(rows) == 2 and all(x["Eligible under current limits"] == "No" for x in rows)
    r = results_fixture().iloc[:1].copy()
    r.loc[0, ["ri_hourly_usd", "effective_ri_hourly_usd"]] = [D(".25"), D(".25")]
    r.loc[0, "ri_annualized_cost_usd"] = D("2190")
    r.loc[0, "annual_savings_vs_od_usd"] = D("-788.40")
    r.loc[0, "break_even_utilization"] = D("1.25")
    r.loc[0, "comparison_status"] = "On-Demand lower modeled cost"
    row = read_csv(build_review_summary(r, D(".8"), 1, D("0")))[0]
    assert row["Annual savings vs On-Demand (USD/year)"] == "-788.40"
    assert row["Break-even runtime (%)"] == "125.00"
    assert row["Comparison status"] == "On-Demand lower modeled cost"


@pytest.mark.parametrize("runtime", [D("-.01"), D("1.01"), D("NaN")])
def test_summary_rejects_invalid_runtime(runtime):
    with pytest.raises(ValueError):
        build_review_summary(results_fixture(), runtime, 1, D("0"))


@pytest.mark.parametrize("change", [
    lambda r: r.drop(columns="annual_savings_vs_od_usd"),
    lambda r: r.iloc[:0],
    lambda r: r.assign(instance_type=["c6i.large", "c6i.xlarge", "c6i.large", "c6i.large"]),
    lambda r: r.assign(price_list_version=["old", "new", "old", "old"]),
    lambda r: r.assign(publication_date=["old", "new", "old", "old"]),
    lambda r: pd.concat([r, r.iloc[:1]], ignore_index=True),
])
def test_summary_rejects_ambiguous_or_incomplete_results(change):
    with pytest.raises(ValueError):
        build_review_summary(change(results_fixture()), D(".8"), 1, D("0"))


def test_download_updates_with_controls_and_matches_displayed_tables():
    served = {}
    original_store = MemoryMediaFileStorage.load_and_get_id

    def record_file(storage, data, mime, kind, filename=None):
        file_id = original_store(storage, data, mime, kind, filename)
        if filename and filename.endswith(".csv"):
            served[file_id] = storage.get_file(file_id)
        return file_id

    with patch.object(st, "download_button", wraps=st.download_button) as download, \
         patch.object(MemoryMediaFileStorage, "load_and_get_id", autospec=True, side_effect=record_file):
        app = AppTest.from_file(str(ROOT / "dashboard.py"), default_timeout=30).run()
        assert not download.called  # Select an instance before exporting.
        app.selectbox(key="instance_type").select("c6i.16xlarge").run()
        assert not app.exception and len(app.get("download_button")) == 1

        def current():
            call = download.call_args.kwargs
            assert call["mime"] == "text/csv"
            file_id = app.get("download_button")[0].proto.url.rsplit("/", 1)[-1].split(".", 1)[0]
            assert served[file_id].content == call["data"]
            assert served[file_id].filename == call["file_name"]
            rows = read_csv(call["data"])
            assert len(rows) == 6
            displayed = {(str(years), r["Purchase option"]): r
                         for years, table in zip((1, 3), app.dataframe[:2])
                         for r in table.value.to_dict("records")}
            for row in rows:
                view = displayed[(row["RI term (years)"], row["Payment option"])]
                for source, shown in [
                    ("Upfront payment (USD)", "Upfront payment (USD)"),
                    ("Annualized RI cost (USD/year)", "Annualized RI cost (USD)"),
                    ("On-Demand annual cost (USD/year)", "On-Demand annual cost (USD)"),
                    ("Annual savings vs On-Demand (USD/year)", "Annual savings vs OD (USD)"),
                ]:
                    assert D(row[source]) == D(view[shown].replace("$", "").replace(",", ""))
                assert row["Break-even runtime (%)"] + "%" == view["Break-even runtime"]
                assert row["Comparison status"] == view["Comparison status"]
            return rows, call["file_name"]

        rows, filename = current()
        no = next(r for r in rows if r["RI term (years)"] == "1" and r["Payment option"] == "No Upfront")
        assert no["Annual savings vs On-Demand (USD/year)"] == "3300.07"
        assert no["Break-even runtime (%)"] == "66.15"
        assert "20261015191316" in filename
        app.number_input(key="runtime_percent").set_value(50).run()
        rows, _ = current()
        no = next(r for r in rows if r["RI term (years)"] == "1" and r["Payment option"] == "No Upfront")
        assert no["Annual savings vs On-Demand (USD/year)"] == "-3848.09"
        assert all(r["Expected billable runtime (%)"] == "50" for r in rows)
        app.selectbox(key="max_years").select(1)
        app.number_input(key="max_upfront").set_value(0.0).run()
        rows, _ = current()
        eligible = [r for r in rows if r["Eligible under current limits"] == "Yes"]
        assert len(eligible) == 1 and eligible[0]["Payment option"] == "No Upfront"
        app.selectbox(key="instance_type").select("c6i.large").run()
        rows, _ = current()
        assert all(r["Instance type"] == "c6i.large" for r in rows)
        assert not app.exception


def test_all_prepared_options_are_exportable_at_zero_and_full_runtime():
    from src.load_data import load_price_options
    from src.scenario import calculate_scenario

    prices = load_price_options(ROOT / "data/processed/c6i_price_options.parquet")
    expected = set(prices[["instance_type", "term_years", "purchase_option"]].itertuples(index=False, name=None))
    for runtime in (D("0"), D("1")):
        seen = set()
        for instance in sorted(prices.instance_type.unique()):
            results = calculate_scenario(prices, instance, runtime)
            cap = results.ri_upfront_usd.max()
            rows = read_csv(build_review_summary(results, runtime, 3, cap))
            keys = [(r["Instance type"], int(r["RI term (years)"]), r["Payment option"]) for r in rows]
            assert len(keys) == len(set(keys))
            assert all(r["Eligible under current limits"] == "Yes" for r in rows)
            if runtime == 0:
                assert all(D(r["On-Demand annual cost (USD/year)"]) == 0 for r in rows)
                assert all(D(r["Annual savings vs On-Demand (USD/year)"]) < 0 for r in rows)
            seen.update(keys)
        assert seen == expected
