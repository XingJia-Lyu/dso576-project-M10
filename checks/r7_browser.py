"""Exercise the four decision controls in a fresh Chrome session.

Run: uv run --no-project --with playwright python checks/r7_browser.py URL
"""
import sys
from time import monotonic, sleep
from playwright.sync_api import TimeoutError as BrowserTimeout, expect, sync_playwright


def run(page, url):
    page.goto(url, wait_until="domcontentloaded")
    deadline = monotonic() + 45
    while monotonic() < deadline:
        frame = next((f for f in page.frames if f.get_by_role("combobox").count()), None)
        if frame:
            break
        sleep(0.25)
    else:
        raise RuntimeError("Dashboard controls did not appear")
    machine = frame.get_by_role("combobox", name="Engineering-approved instance type").first
    runtime = frame.get_by_role("spinbutton", name="Expected billable runtime (%)").first
    cap = frame.get_by_role("spinbutton", name="Maximum upfront payment (USD)").first
    term = frame.get_by_role("combobox", name="Maximum acceptable commitment (years)").first
    table = frame.get_by_test_id("stDataFrame").first

    def select(control, value):
        for attempt in range(3):
            try:
                control.press("Escape")
                control.click()
                control.fill(value)
                frame.get_by_role("option", name=value, exact=True).first.click(timeout=3500)
                page.wait_for_timeout(400)
                expect(frame.locator(".stApp")).to_have_attribute("data-test-script-state", "notRunning", timeout=15000)
                return
            except BrowserTimeout:
                if attempt == 2:
                    raise

    def number(control, value):
        control.fill(str(value))
        control.press("Enter")
        page.wait_for_timeout(400)
        expect(frame.locator(".stApp")).to_have_attribute("data-test-script-state", "notRunning", timeout=15000)

    def inputs(machine_name, percentage):
        expect(frame.get_by_text("Purchase options · " + machine_name, exact=True)).to_be_visible()
        tile = frame.get_by_test_id("stMetric").filter(has_text="Expected billable runtime")
        expect(tile.get_by_test_id("stMetricValue")).to_have_text(f"{percentage:.2f}%")
        expect(table).to_be_visible()

    expect(frame.get_by_text("Select an instance type to compare purchase options.")).to_be_visible()
    failures = []
    for i in range(8):
        name = ["c6i.large", "c6i.xlarge"][i % 2]
        years = ["1", "3"][i % 2]
        budget = [0, 200, 400, 1000][i % 4]
        pct = [80, 60, 0, 100][i % 4]
        if i % 2 == 0:
            select(machine, name)
            select(term, years)
            number(cap, budget)
            number(runtime, pct)
        else:
            number(runtime, pct)
            number(cap, budget)
            select(term, years)
            select(machine, name)
        inputs(name, pct)
        actual_cap = float(cap.input_value())
        if actual_cap != budget:
            print(f"CAP MISMATCH: entered {budget}, displayed {actual_cap}", flush=True)
            failures.append(i + 1)
        expect(frame.get_by_text("Plan within your constraints", exact=True)).to_be_visible()
        expect(frame.get_by_test_id("stException")).to_have_count(0)
        print(f"Cycle {i+1}: {name}; {years}y; cap {budget}; runtime {pct}%; displayed cap {actual_cap:g}", flush=True)

    select(machine, "c6i.large")
    number(runtime, 80)
    inputs("c6i.large", 80)
    expect(frame.get_by_text("On-Demand baseline:", exact=False).filter(has_text="$595.68").first).to_be_visible()
    print("80% annual On-Demand baseline $595.68 verified.", flush=True)
    runtime.fill("101")
    error = frame.get_by_role("alert").filter(has_text="0 to 100%")
    print(f"101% before Enter: prices visible={table.is_visible()}, validation alert visible={error.is_visible()}", flush=True)
    invalid_hidden = not table.is_visible() and error.is_visible()
    number(runtime, 60)
    inputs("c6i.large", 60)
    expect(frame.get_by_text("On-Demand baseline:", exact=False).filter(has_text="$446.76").first).to_be_visible()
    print("60% annual On-Demand baseline $446.76 verified.", flush=True)
    if failures:
        print(f"Custom budget did not persist in cycles {failures}", flush=True)
        raise AssertionError("Custom upfront budget was lost")
    if not invalid_hidden:
        raise AssertionError("O4 stale-price protection missing on this build")


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        try:
            run(browser.new_page(), sys.argv[1])
        finally:
            browser.close()
