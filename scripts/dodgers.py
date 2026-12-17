"""Compare Dodgers slugging against left- and right-handed pitchers.

Run from the repository root with uv run --locked python -m scripts.dodgers.
"""

import json
from datetime import date

from config.environment import BASE_DIR
from ingestion.queries.service import Service

EXAMPLE = BASE_DIR / "documentation/ingestion/examples/dodgers.json"


def show_split(label, cells):
    """Show the arithmetic and return the unrounded rate for comparison."""
    if any(cells[key]["status"] != "valid" for key in ("tb", "ab", "slg")):
        print(f"{label:<22}  SLG unavailable")
        return None

    bases = cells["tb"]["value"]
    at_bats = cells["ab"]["value"]
    slugging = cells["slg"]["value"]
    print(f"{label:<22}  {bases:3} total bases / {at_bats:3} at-bats = {slugging:.3f} SLG")
    return slugging


def main():
    service = Service()
    query = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    window = query["window"]
    cutoff = date.fromisoformat(window["as_of"]).strftime("%B %d, %Y")
    print("Did the Dodgers hit for more power against lefties or righties?")
    print(f"Last {window['n']} completed regular-season games through {cutoff}", flush=True)

    rates = {}
    league_issues = set()
    for hand, label in (("L", "Left-handed pitchers"), ("R", "Right-handed pitchers")):
        query["event_filters"] = {"pitcher_hand": hand}
        result = service.query_stats(query)
        if not result.get("rows"):
            if "snapshot_unavailable" in result["reasons"]:
                raise SystemExit(
                    "Statistics unavailable. Check the local dataset with "
                    "uv run --locked python -m ingestion doctor."
                )
            raise SystemExit(f"Statistics unavailable ({', '.join(result['reasons'])})")

        if hand == "L":
            # Reuse the exact games and snapshot, changing only the pitcher's hand.
            sample = result["sample"]
            if sample["state"] != "known-nonempty" or sample["count"] != window["n"]:
                raise SystemExit("The full set of Dodgers games could not be verified.")
            query["sample_ref"] = sample["sample_ref"]
            print(f"\n{result['data_kind'].capitalize()} data | Same {sample['count']} games for both groups")
            print("Slugging percentage (SLG) measures bases earned from hits per at-bat.")
            print("A single counts for one base, a double for two, a triple for three")
            print("and a home run for four.\n")

        team, league = result["rows"]
        rates[hand] = show_split(label, team["cells"])
        if league["cells"]["slg"]["status"] != "valid":
            league_issues.update(result["reasons"] or ["unavailable"])

    if None in rates.values():
        print("\nWe need both slugging percentages to compare the two groups.")
    elif rates["L"] == rates["R"]:
        print("\nThe Dodgers slugged equally well against both groups in these games.")
    else:
        side = "left" if rates["L"] > rates["R"] else "right"
        print(f"\nThe Dodgers hit for more power against {side}-handed pitchers in these games.")

    # if league_issues:
    #     print("\nComparison with the rest of the National League unavailable.")
    #     if "unknown_completion" in league_issues:
    #         print(f"We couldn't confirm every league game was final by {cutoff}.")


if __name__ == "__main__":
    main()
