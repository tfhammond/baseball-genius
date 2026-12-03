"""Check demonstrations independently from retained CSV/JSON, then record values and membership."""

import csv
import io
import json
import zipfile
from collections import defaultdict
from datetime import date, datetime
from urllib.parse import parse_qs, urlsplit

from ..acquisition.sources import write_json
from ..database.snapshots import ROOT, open_version, pin
from ..queries.service import Service
from .benchmark import DOCS


def main():
    with pin(ROOT) as version:
        _, db = open_version(ROOT, version)
        with db:
            verify(version, db)


def verify(version, db):
    service = Service()

    def input_file(key):
        manifest = db.execute(
            "select manifest from meta.import_batches where batch=?", [key]
        ).fetchone()[0]
        return ROOT / json.loads(manifest)["file"]

    def request(name):
        return dict(
            json.loads((DOCS / "examples" / (name + ".json")).read_text()),
            snapshot_id=version,
        )

    def compact(result, expected="complete"):
        assert result["analysis"] == expected, result["reasons"]
        return dict(
            analysis=result["analysis"],
            reasons=result["reasons"],
            sample=result["sample"],
            membership=service.get_analysis_evidence(result["analysis_id"])[
                "membership"
            ],
            rows=result["rows"],
            method=result["method"],
        )

    with zipfile.ZipFile(input_file("retrosheet-2025")) as archive:

        def rows(name):
            return csv.DictReader(
                io.TextIOWrapper(
                    archive.open("2025" + name + ".csv"), encoding="utf-8-sig"
                )
            )

        games = {g["gid"]: g for g in rows("gameinfo") if g["gametype"] == "regular"}
        assert len(games) == 2430
        box_fields = (
            "b_pa",
            "b_ab",
            "b_h",
            "b_d",
            "b_t",
            "b_hr",
            "b_r",
            "p_ipouts",
            "p_er",
        )
        checked = {
            (r["gid"], r["team"]): tuple(int(r[k]) for k in box_fields)
            for r in rows("teamstats")
            if r["gid"] in games and r["stattype"] == "value"
        }
        hicks = next(
            row
            for row in rows("pitching")
            if row["gid"] == "SFN202504220"
            and row["id"] == "hickj002"
            and row["stattype"] == "value"
        )
        actual = db.execute(
            "select gid,team,"
            + ",".join(box_fields)
            + " from stats.team_game where batch='retrosheet-2025' and gametype='regular' and stattype='value'"
        ).fetchall()
        assert len(checked) == len(actual) == 4860
        assert all(checked[gid, team] == tuple(values) for gid, team, *values in actual)
        box_totals = dict(
            zip(box_fields, map(sum, zip(*checked.values())), strict=True)
        )
        schedule = json.loads(input_file("schedule-2025").read_text())
        expected = {
            g["gamePk"]
            for d in schedule["dates"]
            for g in d["games"]
            if g["status"]["detailedState"] in ("Final", "Completed Early")
        }
        assert expected == {
            int(x[0])
            for x in db.execute(
                "select game_pk from core.game_source_ids where year(official_date)=2025"
            ).fetchall()
        }
        ids = sorted(
            (k for k, g in games.items() if "LAN" in (g["visteam"], g["hometeam"])),
            key=lambda k: (games[k]["date"], games[k]["number"], k),
            reverse=True,
        )[:20]
        with input_file("lahman-Teams").open() as inp:
            nl_teams = {
                r["teamIDretro"]: r["name"]
                for r in csv.DictReader(inp)
                if r["yearID"] == "2025"
                and r["lgID"] == "NL"
                and r["teamIDretro"] != "LAN"
            }
            nl = set(nl_teams)
        low, high = (
            min(games[k]["date"] for k in ids),
            max(games[k]["date"] for k in ids),
        )
        sums = defaultdict(lambda: [0, 0])
        halves = defaultdict(list)
        for p in rows("plays"):
            if p["gid"] == "CHN202503180" and p["batteam"] == "LAN":
                halves[p["inning"]].append(p)
            team = p["batteam"]
            if p["pa"] != "1" or p["gid"] not in games:
                continue
            if p["gid"] in ids and team == "LAN":
                cohort = "LAN"
            elif team in nl and low <= games[p["gid"]]["date"] <= high:
                cohort = "NL"
            else:
                continue
            tally = sums[cohort, p["pithand"]]
            tally[0] += sum(
                i * int(p[k])
                for i, k in enumerate(("single", "double", "triple", "hr"), 1)
            )
            tally[1] += int(p["ab"])
        expected_walks = []
        for half in halves.values():
            anchor = next((p for p in half if p["pa"] == "1"), None)
            if anchor and anchor["walk"] == "1":
                expected_walks.append(
                    sum(
                        int(p["runs"]) for p in half if int(p["pn"]) > int(anchor["pn"])
                    )
                )
    left_request = request("dodgers")
    home_day = "2025-09-21"
    home = service.query_stats(
        dict(
            left_request,
            window=dict(type="date_range", season=2025, start=home_day, end=home_day),
            within_window_game_filters={"location": "home"},
        )
    )
    compared = service.get_analysis_evidence(home["analysis_id"])["comparison"]
    expected_home = {
        str(g["gamePk"])
        for bucket in schedule["dates"]
        for g in bucket["games"]
        if g["officialDate"] == home_day
        and g["gamePk"] in expected
        and g["teams"]["home"]["team"]["name"] in nl_teams.values()
    }
    assert (
        home["analysis"] == "complete"
        and expected_home == {g["game_pk"] for g in compared}
        and all(g["vishome"] == "h" for g in compared)
    )
    hicks_result = service.query_stats(
        dict(
            contract_version="1",
            snapshot_id=version,
            domain="pitching",
            metrics=["outs", "er"],
            subjects=[dict(type="player", id="hicksjo03")],
            competition_scope="NL",
            window=dict(
                type="date_range", season=2025, start="2025-04-22", end="2025-04-22"
            ),
        )
    )
    hicks_cells = hicks_result["rows"][0]["cells"]
    assert [hicks_cells[k]["value"] for k in ("outs", "er")] == [
        int(hicks["p_ipouts"]),
        int(hicks["p_er"]),
    ]
    jeter = service.query_stats(
        dict(
            contract_version="1",
            snapshot_id=version,
            domain="pitching",
            metrics=["outs", "era"],
            subjects=[dict(type="player", id="jeterde01")],
            competition_scope="AL",
            window=dict(type="season_range", start=2000, end=2000),
        )
    )
    assert (
        jeter["sample"]["state"] == "known-empty"
        and jeter["rows"][0]["cells"]["outs"]["value"] == 0
        and jeter["rows"][0]["cells"]["era"]["status"] == "undefined"
    )
    cleveland = service.analyze_events(
        dict(
            request("contains"),
            template="ends_with_pitch",
            games=[["ANA202504050", "CLE"]],
        )
    )
    assert cleveland["analysis"] == "complete"
    # Retained Savant records have four strikeouts and a single ending on sliders.
    assert [cleveland["rows"][0]["cells"][k]["value"] for k in ("tb", "ab")] == [1, 5]
    relocated = db.execute(
        "select team,source_vishome,vishome from core.team_games where gid='WAS202007290' and game_pk='630916' order by team"
    ).fetchall()
    assert relocated == [("TOR", "v", "h"), ("WAS", "h", "v")]
    cutoff = date.fromisoformat(left_request["window"]["as_of"])
    finals = {}
    for key, manifest in db.execute(
        "select batch,manifest from meta.import_batches where starts_with(batch,'final-')"
    ).fetchall():
        receipt = json.loads(manifest)
        raw = json.loads((ROOT / receipt["file"]).read_text())
        assert (
            raw["gameData"]["status"]["abstractGameState"] == "Final"
            and key == f"final-{raw['gamePk']}"
        )
        timecode = parse_qs(urlsplit(receipt["url"]).query).get("timecode")
        finals[raw["gamePk"]] = (
            datetime.strptime(timecode[0], "%Y%m%d_%H%M%S")
            if timecode
            else datetime.fromisoformat(receipt["retrieved"])
        ).date()
    league_gaps = sorted(
        g["gamePk"]
        for bucket in schedule["dates"]
        for g in bucket["games"]
        if low <= g["officialDate"].replace("-", "") <= high
        and g["gamePk"] in expected
        and any(s["team"]["name"] in nl_teams.values() for s in g["teams"].values())
        and finals.get(g["gamePk"], date.max) > cutoff
    )
    left = service.query_stats(left_request)
    right = service.query_stats(
        dict(
            left_request,
            sample_ref=left["analysis_id"],
            event_filters={"pitcher_hand": "R"},
        )
    )
    assert right["sample"]["digest"] == left["sample"]["digest"]
    assert ids == [
        g["gid"]
        for g in service.get_analysis_evidence(left["analysis_id"])["membership"]
    ]
    for hand, result in [("L", left), ("R", right)]:
        for row in result["rows"]:
            if row["subject"]["type"] == "league" and league_gaps:
                assert (
                    result["benchmark"]["state"] == "unresolved"
                    and "unknown_completion" in result["reasons"]
                )
                assert all(cell["value"] is None for cell in row["cells"].values())
                continue
            assert sums[row["subject"]["id"], hand] == [
                row["cells"][k]["value"] for k in ("tb", "ab")
            ]
    # The same games can be independently checked once all final statuses have been observed.
    later = service.query_stats(
        dict(
            left_request,
            window=dict(left_request["window"], as_of=max(finals.values()).isoformat()),
        )
    )
    for row in later["rows"]:
        assert sums[row["subject"]["id"], "L"] == [
            row["cells"][k]["value"] for k in ("tb", "ab")
        ]
    walks = service.analyze_events(request("walks"))
    assert len(expected_walks) == walks["sample"]["count"]
    assert sum(expected_walks) == walks["rows"][0]["cells"]["subsequent_runs"]["value"]
    with input_file("savant-2025-09-28").open(encoding="utf-8-sig") as inp:
        pitches = defaultdict(list)
        for p in csv.DictReader(inp):
            if p["away_team"] == "LAD" and p["inning_topbot"] == "Top":
                pitches[p["at_bat_number"]].append(p)
    research = {}
    for template in ("contains_pitch", "ends_with_pitch"):
        result = service.analyze_events(dict(request("contains"), template=template))
        tally = [0, 0]
        for group in pitches.values():
            terminal = max(group, key=lambda p: int(p["pitch_number"]))
            if terminal["events"] in ("", "truncated_pa"):
                continue
            membership = group if template == "contains_pitch" else [terminal]
            if any(p["pitch_type"] == "SL" for p in membership):
                tally[0] += {"single": 1, "double": 2, "triple": 3, "home_run": 4}.get(
                    terminal["events"], 0
                )
                tally[1] += terminal["events"] not in (
                    "walk",
                    "intent_walk",
                    "sac_fly",
                    "sac_bunt",
                    "hit_by_pitch",
                    "catcher_interf",
                )
        assert tally == [result["rows"][0]["cells"][k]["value"] for k in ("tb", "ab")]
        research[template] = compact(result)
    stints = service.query_stats(request("stints"))
    with input_file("lahman-Batting").open() as inp:
        sample = [
            r
            for r in csv.DictReader(inp)
            if r["yearID"] == "2025" and r["playerID"] == "baderha01"
        ]
        assert (
            len(sample) == 2
            and sum(int(r["AB"]) for r in sample)
            == stints["rows"][0]["cells"]["ab"]["value"]
        )
    current = service.get_live_game(778563)
    live = {}
    for side, t in current["boxscore"].items():
        totals = t["teamStats"]["pitching"]
        outs, thirds = totals["inningsPitched"].split(".")
        expected_outs = int(outs) * 3 + int(thirds)
        team = "LAN" if side == "away" else "CHN"
        runs = current["linescore"]["teams"][side]["runs"]
        assert (expected_outs, totals["earnedRuns"], runs) == db.execute(
            "select p_ipouts,p_er,b_r from stats.team_game where gid='CHN202503180' and team=? and stattype='value'",
            [team],
        ).fetchone()
        live[team] = dict(
            outs=expected_outs,
            er=totals["earnedRuns"],
            players=len(t["players"]),
            runs=runs,
        )
    with zipfile.ZipFile(input_file("retrosheet-1910")) as archive:
        it = csv.DictReader(io.TextIOWrapper(archive.open("1910batting.csv")))
        variant = next(row for row in it if row["stattype"] == "official")
    variant_key = [variant[k] for k in ("gid", "team", "id")]
    basis = db.execute(
        """select stattype,b_h,b_ab from stats.batting_game
             where gid=? and team=? and id=? order by stattype""",
        variant_key,
    ).fetchall()
    assert {row[0] for row in basis} >= {"official", "value"}
    assert next(row[1:] for row in basis if row[0] == "official") == tuple(
        int(variant[k]) if variant[k] else None for k in ("b_h", "b_ab")
    )
    report = dict(
        snapshot=version,
        regular_games=len(games),
        checked_team_lines=len(checked),
        checked_box_components=box_totals,
        historical_variant=dict(
            key=variant_key, columns=["stattype", "H", "AB"], rows=basis
        ),
        current_schedule=service.get_current_schedule("2026-12-01"),
        schedule_matches=len(expected),
        home_benchmark=dict(
            day=home_day, team_games=len(compared), game_pks=sorted(expected_home)
        ),
        designated_sides=dict(
            game_pk="630916",
            columns=["team", "source_vishome", "vishome"],
            rows=relocated,
        ),
        hicks_pitching=dict(
            outs=hicks_cells["outs"]["value"], earned_runs=hicks_cells["er"]["value"]
        ),
        jeter_pitching_sample=jeter["sample"]["state"],
        cleveland_terminal_slider=cleveland["rows"][0]["cells"],
        game_ids=ids,
        left=compact(left, "partial" if league_gaps else "complete"),
        right=compact(right, "partial" if league_gaps else "complete"),
        finality_gaps_at_requested_cutoff=league_gaps,
        verified_later_comparison=dict(
            as_of=later["request"]["window"]["as_of"], result=compact(later)
        ),
        benchmark_team_games=left["benchmark"]["count"],
        walks=compact(walks),
        research=research,
        stints=compact(stints),
        historical=compact(service.query_stats(request("historical"))),
        live=dict(
            teams=live,
            retrieved=current["retrieved"],
            source_timestamp=current["source_timestamp"],
            status=current["game_state"],
        ),
    )
    write_json(DOCS / "reports" / "verification.json", report)
    print(
        "Verified recent season, native stints, final box score, both hands and research templates",
        version,
    )


if __name__ == "__main__":
    main()
