"""One RI purchase plus an On-Demand remainder over a finite demand horizon."""
from decimal import Decimal, InvalidOperation, localcontext

import pandas as pd

from src.decision import eligible_options


def _decimal(value, message):
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(message) from exc
    if not number.is_finite():
        raise ValueError(message)
    return number


def calculate_project_costs(results, project_months, utilization, max_years, max_upfront):
    """Use selected-instance price components, never prorated annualized totals.

    A modeled month is 730 hours. Buy one eligible RI at project start, pay its
    entire obligation, then use On-Demand if the project outlasts that RI.
    Runtime applies to project demand and OD charges, never to RI obligations.
    There is no renewal, reuse, resale or assumption of existing coverage.
    """
    month_error = "Project months must be a finite positive whole number."
    months = _decimal(project_months, month_error)
    if months <= 0 or months != months.to_integral_value():
        raise ValueError(month_error)
    runtime_error = "Expected project runtime must be finite and between 0 and 1."
    runtime = _decimal(utilization, runtime_error)
    if not 0 <= runtime <= 1:
        raise ValueError(runtime_error)
    identity = ("instance_type", "on_demand_hourly_usd", "price_list_version", "publication_date")
    if results.empty or any(
        name not in results or results[name].isna().any() or results[name].nunique() != 1
        for name in identity
    ):
        raise ValueError("Project options must use the same instance and price snapshot.")
    price_error = "The On-Demand hourly price must be positive and finite."
    price = _decimal(results.iloc[0].on_demand_hourly_usd, price_error)
    if price <= 0:
        raise ValueError(price_error)
    eligible = eligible_options(results, max_years, max_upfront)
    with localcontext() as context:
        context.prec = 28
        project_hours = months * Decimal(730)
        baseline = price * runtime * project_hours
        records = [dict(
            strategy="On-Demand only", term_years=0, purchase_option="On-Demand",
            ri_upfront_usd=Decimal(0), full_ri_cost_usd=Decimal(0),
            on_demand_cost_usd=baseline, total_cost_usd=baseline,
        )]
        for row in eligible.itertuples():
            charge_error = "RI charges must be finite and nonnegative."
            upfront = _decimal(row.ri_upfront_usd, charge_error)
            hourly = _decimal(row.ri_hourly_usd, charge_error)
            if upfront < 0 or hourly < 0 or row.term_years not in (1, 3):
                raise ValueError(charge_error)
            years = int(row.term_years)
            term_hours = Decimal(8760) * years
            full_ri = upfront + hourly * term_hours
            remaining_hours = max(project_hours - term_hours, Decimal(0))
            remainder = price * runtime * remaining_hours
            strategy = f"{years}-year {row.purchase_option}"
            if remaining_hours:
                strategy += " + On-Demand remainder"
            records.append(dict(
                strategy=strategy, term_years=years, purchase_option=row.purchase_option,
                ri_upfront_usd=upfront, full_ri_cost_usd=full_ri,
                on_demand_cost_usd=remainder, total_cost_usd=full_ri + remainder,
            ))
    return pd.DataFrame(records)
