"""O8: serialize the current comparison for internal review, without recalculating it."""
import csv
from decimal import Decimal
import io

from src.decision import eligible_options
from src.filter_rates import PAYMENTS, SCOPE
from src.views import handoff_error, percent, usd

LIMITS = (
    "One instance-equivalent; 8,760 hours per modeled year; constant public snapshot "
    "prices and expected billable runtime (not CPU utilization). RI charges remain "
    "payable regardless of runtime. Annualized cost is not a payment schedule. "
    "Excludes actual company usage, private discounts, credits, existing commitments, "
    "capital costs, storage, network and taxes. Estimates are not realized savings."
)


def amount(value):
    """Same displayed dollars as the UI, with units in the CSV column heading."""
    return usd(value).replace("$", "").replace(",", "")


def build_review_summary(results, utilization: Decimal, max_years: int, max_upfront) -> bytes:
    """All options for one selected instance; Yes/No flags identify the current shortlist.

    Receives the same calculated results and controls as the view. Does no file I/O,
    mutates no input, and introduces no alternative financial formula. Dollar values
    and break-even percentages follow the screen; hourly rates retain full precision.
    """
    if not isinstance(utilization, Decimal) or not utilization.is_finite() or not 0 <= utilization <= 1:
        raise ValueError("Expected billable runtime must be finite and between 0 and 1.")
    if results.empty:
        raise ValueError("Select an instance with valid comparison results before exporting.")
    if "instance_type" not in results.columns:
        raise ValueError("Missing result columns.")
    instance = results.instance_type.iloc[0]
    error = handoff_error(results, instance)
    if error:
        raise ValueError(error)
    if not str(instance).startswith("c6i."):
        raise ValueError("Review summaries support the app's fixed C6i scope only.")
    if any(not str(results.iloc[0][c]).strip() for c in ("price_list_version", "publication_date")):
        raise ValueError("Missing price snapshot identity.")
    if results.duplicated(["instance_type", "term_years", "purchase_option"]).any():
        raise ValueError("Duplicate purchase options in comparison results.")
    eligible = eligible_options(results, max_years, max_upfront)
    keys = {(int(r.term_years), r.purchase_option) for r in eligible.itertuples()}
    budget = Decimal(str(max_upfront))
    source = results.iloc[0]
    common = {
        "Instance type": str(instance),
        "Region": SCOPE["Region Code"],
        "Operating system": SCOPE["Operating System"],
        "Tenancy": SCOPE["Tenancy"],
        "Capacity status": SCOPE["CapacityStatus"],
        "Pre-installed software": SCOPE["Pre Installed S/W"],
        "License model": SCOPE["License Model"],
        "Expected billable runtime (%)": format((utilization * 100).normalize(), "f"),
        "Maximum commitment (years)": str(int(max_years)),
        "Maximum upfront payment (USD)": format(budget, f".{max(2, -budget.as_tuple().exponent)}f"),
        "AWS price-list version": str(source.price_list_version),
        "AWS publication date (UTC)": str(source.publication_date),
        "On-Demand rate (USD/hour)": str(source.on_demand_hourly_usd),
    }
    ordered = results.copy()
    ordered["_payment_order"] = ordered.purchase_option.map({p:i for i,p in enumerate(PAYMENTS)})
    ordered = ordered.sort_values(["term_years", "_payment_order"])
    rows = []
    for r in ordered.itertuples():
        rows.append(common | {
            "RI term (years)": str(int(r.term_years)),
            "Payment option": r.purchase_option,
            "Eligible under current limits": "Yes" if (int(r.term_years), r.purchase_option) in keys else "No",
            "Upfront payment (USD)": amount(r.ri_upfront_usd),
            "Recurring RI rate (USD/hour)": str(r.ri_hourly_usd),
            "Effective RI rate (USD/hour)": str(r.effective_ri_hourly_usd),
            "Annualized RI cost (USD/year)": amount(r.ri_annualized_cost_usd),
            "On-Demand annual cost (USD/year)": amount(r.on_demand_annual_cost_usd),
            "Annual savings vs On-Demand (USD/year)": amount(r.annual_savings_vs_od_usd),
            "Break-even runtime (%)": percent(r.break_even_utilization, utilization).removesuffix("%"),
            "Comparison status": r.comparison_status,
            "Model assumptions and limits": LIMITS,
        })
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8-sig")
