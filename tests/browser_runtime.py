"""Run against a running dashboard with Chrome installed:
uv run --no-project --with playwright python tests/browser_runtime.py http://localhost:8501
"""
import sys

from playwright.sync_api import expect, sync_playwright


def check_runtime(page, url):
    page.goto(url)
    page.get_by_role("combobox").first.click()
    page.get_by_role("option", name="c6i.large", exact=True).click()

    field = page.get_by_role("spinbutton", name="Expected billable runtime (%)")
    table = page.get_by_test_id("stDataFrame").first
    recommendation = page.get_by_text("Plan within your constraints", exact=True)
    error = page.get_by_role("alert").filter(has_text="0 to 100%")
    expect(field).to_have_value("80")
    expect(table).to_be_visible()
    expect(recommendation).to_be_visible()
    for invalid, valid in [("101", "100"), ("-1", "0")]:
        field.fill(invalid)
        expect(table).to_be_hidden()
        expect(recommendation).to_be_hidden()
        expect(error).to_be_visible()
        field.press("Enter")
        expect(table).to_be_hidden()
        expect(error).to_be_visible()

        field.fill(valid)
        expect(table).to_be_hidden()  # The replacement value is still pending.
        field.press("Enter")
        expect(error).to_be_hidden()
        expect(table).to_be_visible()
        expect(recommendation).to_be_visible()
        runtime_tile = page.get_by_test_id("stMetric").filter(has_text="Expected billable runtime")
        expect(runtime_tile.get_by_test_id("stMetricValue")).to_have_text(f"{valid}.00%")
        print(f"{invalid}%: error shown, old results hidden. {valid}%: results restored.")


if __name__ == "__main__":
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        try:
            check_runtime(browser.new_page(), sys.argv[1])
        finally:
            browser.close()
