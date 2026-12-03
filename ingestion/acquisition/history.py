"""Backfill tracking by official game date, checkpointing both raw and typed data."""

import argparse
import json
import time
from datetime import datetime, timezone

import duckdb

from ..database.backfill import partition, prepare
from .savant import daily_url
from .sources import ROOT, acquire, completed_regular_game, write_json


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--start", type=int, required=True)
    p.add_argument("--end", type=int, required=True)
    args = p.parse_args()
    if not 2008 <= args.start <= args.end <= 2025:
        p.error("supported historical overlap is 2008–2025")
    failures = []
    for year in range(args.end, args.start - 1, -1):
        schedule = acquire(
            ROOT,
            f"schedule-{year}",
            f"https://statsapi.mlb.com/api/v1/schedule?sportId=1&season={year}&gameTypes=R",
            "json",
        )
        if "file" not in schedule:
            failures.append(schedule["key"])
            continue
        games = json.loads((ROOT / schedule["file"]).read_text())["dates"]
        dates = sorted(
            {
                g["officialDate"]
                for d in games
                for g in d["games"]
                if completed_regular_game(g)
            }
        )
        state = dict(year=year, requested=dates, normalized=[], failed={})
        for day in dates:
            key = "savant-" + day
            url = daily_url(day)
            receipt_path = ROOT / "batches" / (key + ".json")
            cached = (
                receipt_path.exists()
                and (
                    partition(ROOT, json.loads(receipt_path.read_text()))
                    / "manifest.json"
                ).exists()
            )
            batch = acquire(ROOT, key, url, "csv")
            try:
                if "file" not in batch:
                    raise ValueError(batch.get("error", batch["status"]))
                prepare(ROOT, batch)
                state["normalized"].append(day)
            except (OSError, ValueError, duckdb.Error) as exc:
                state["failed"][day] = str(exc)
                failures.append(key)
            state["updated"] = datetime.now(timezone.utc).isoformat()
            write_json(ROOT / "history" / f"{year}.json", state)
            print(
                key,
                "normalized" if day not in state["failed"] else "rejected",
                flush=True,
            )
            if not cached:
                time.sleep(0.5)
    raise SystemExit(bool(failures))


if __name__ == "__main__":
    main()
