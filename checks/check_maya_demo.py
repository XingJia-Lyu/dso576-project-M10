"""Compare the seven project totals visible at 03:21 in demo.mp4 with AWS rates."""
import argparse
from pathlib import Path

from check_original_prices import read_original, usd


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw_csv", type=Path, help="Original us-east-1 AWS EC2 CSV")
    source = read_original(parser.parse_args().raw_csv)
    if source["metadata"]["Version"] != "20261015191316":
        parser.error("The recording uses AWS price version 20261015191316.")

    project_hours = 18 * 730
    costs = {}
    for (instance, years, payment), option in source["options"].items():
        if instance != "c6i.large" or years > 3 or option["ri_upfront_usd"] > 856:
            continue
        term_hours = years * 8760
        obligation = option["ri_upfront_usd"] + term_hours * option["ri_hourly_usd"]
        uncovered_hours = max(0, project_hours - term_hours)
        rate = option["on_demand_hourly_usd"]
        costs[f"{years}y {payment}"] = obligation + uncovered_hours * rate
        costs["On-Demand only"] = project_hours * rate

    # Transcribed from the recorded app after calculating the reference costs.
    video = {
        "1y All Upfront": "$832.30", "1y Partial Upfront": "$841.89",
        "3y All Upfront": "$856.00", "1y No Upfront": "$864.87",
        "3y Partial Upfront": "$910.17", "3y No Upfront": "$983.40",
        "On-Demand only": "$1,116.90",
    }
    if costs.keys() != video.keys():
        raise SystemExit("The source-derived strategy set differs from the recorded table.")
    print("Strategy | AWS calculation | Recorded app")
    for strategy in sorted(costs, key=costs.get):
        print(f"{strategy} | {usd(costs[strategy])} | {video[strategy]}")
    if any(usd(costs[s]) != video[s] for s in costs):
        raise SystemExit("Project totals disagree.")
    winners = [s for s in costs if costs[s] == min(costs.values())]
    if winners != ["1y All Upfront"]:
        raise SystemExit(f"The source-derived minimum differs from the recording: {winners}")
    print("7 of 7 totals match. Lowest: 1y All Upfront + On-Demand remainder.")


if __name__ == "__main__":
    main()
