"""Validate one date/era against native CSV records and report every team-side's verdict."""

import argparse
import csv
import json
import math
from datetime import date

from ..acquisition.sources import write_json
from ..database.snapshots import ROOT, open_version, pin
from ..queries.service import Service, records
from .benchmark import DOCS


def verify(root, day):
    with pin(root) as version:
        _, db = open_version(root, version)
        with db:
            verify_day(root, day, version, db)


def verify_day(root, day, version, db):
    service = Service(root)
    batch = "savant-" + day
    receipt = json.loads(
        db.execute(
            "select manifest from meta.import_batches where batch=?", [batch]
        ).fetchone()[0]
    )
    with (root / receipt["file"]).open(encoding="utf-8-sig") as inp:
        source = list(csv.DictReader(inp))
    sides = records(
        db,
        """select g.gid,g.game_pk,g.vishome,s.teamID from core.team_games g join core.team_seasons s
              on s.teamIDretro=g.team and s.yearID=g.season where g.official_date=? and g.gametype='regular' order by g.gid,g.team""",
        [day],
    )
    results = []
    for side in sides:
        request = dict(
            contract_version="1",
            snapshot_id=version,
            domain="tracking",
            competition_scope="AL+NL",
            subjects=[dict(type="team", id=side["teamID"])],
            metrics=["physical_pitches", "velocity_mph"],
            event_filters=dict(pitch_type="SL"),
            window=dict(type="date_range", season=int(day[:4]), start=day, end=day),
        )
        result = service.query_stats(request)
        if result["sample"]["count"] != 1:
            # Multiple games are included by the date-range service; validate those as one sample.
            membership = service.get_analysis_evidence(result["analysis_id"])[
                "membership"
            ]
            ids = {
                (g["game_pk"], "Bot" if g["vishome"] == "h" else "Top")
                for g in membership
            }
        else:
            ids = {(side["game_pk"], "Bot" if side["vishome"] == "h" else "Top")}
        rows = [
            p
            for p in source
            if (p["game_pk"], p["inning_topbot"]) in ids
            and p["pitch_type"] == "SL"
            and p["description"] not in ("automatic_ball", "automatic_strike")
        ]
        speeds = [float(p["release_speed"]) for p in rows if p["release_speed"]]
        cells = result["rows"][0]["cells"]
        if result["analysis"] == "complete":
            assert len(rows) == cells["physical_pitches"]["value"]
            if speeds:
                assert math.isclose(
                    sum(speeds) / len(speeds), cells["velocity_mph"]["value"]
                )
            else:
                assert cells["velocity_mph"]["status"] == "undefined"
        results.append(
            dict(
                **side,
                status=result["analysis"],
                reasons=result["reasons"],
                observed=len(rows),
                value=cells["physical_pitches"]["value"],
                mean_velocity=cells["velocity_mph"]["value"],
            )
        )
    baseline = json.loads((DOCS / "reports/tracking-baseline.json").read_text())
    if day in baseline:
        verified = {
            row["gid"] + "/" + row["teamID"]
            for row in results
            if row["status"] == "complete"
        }
        lost = set(baseline[day]) - verified
        if lost:
            raise AssertionError(
                f"previously verified tracking coverage missing: {sorted(lost)}"
            )
    write_json(
        DOCS / "reports" / ("tracking-" + day + ".json"),
        dict(day=day, snapshot=version, source_sha=receipt["sha256"], sides=results),
    )
    print(
        day, sum(r["status"] == "complete" for r in results), "complete of", len(sides)
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("day", type=date.fromisoformat)
    verify(ROOT, p.parse_args().day.isoformat())


if __name__ == "__main__":
    main()
