"""Offline checks for the boundaries between acquisition, publication and serving."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ingestion.acquisition import finality, replay, sources
from ingestion.database.snapshots import active, build, open_version, publish
from ingestion.database.tracking_refresh import refresh
from ingestion.queries.service import Service


class Inputs(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_changed_url_is_refetched_and_failed_replay_preserves_the_receipt(self):
        first, second = (self.root / name for name in ("first.csv", "second.csv"))
        first.write_text("a,b\n1,2\n")
        second.write_text("a,b\n1,3\n")
        key = "example"
        original = sources.acquire(self.root, key, first.as_uri(), "csv")
        current = sources.acquire(self.root, key, second.as_uri(), "csv")
        self.assertEqual(current["sha256"], sources.sha(second))
        self.assertNotEqual(current["sha256"], original["sha256"])
        manifest = self.root / "pinned.json"
        sources.write_json(manifest, [original])
        (self.root / original["file"]).unlink()
        first.write_text("a,b\n1,4\n")
        with (
            patch.object(replay, "ROOT", self.root),
            patch("sys.argv", ["replay", str(manifest)]),
        ):
            with self.assertRaisesRegex(SystemExit, "Pinned bytes unavailable"):
                replay.main()
        self.assertEqual(
            json.loads((self.root / "batches/example.json").read_text()), current
        )
        self.assertFalse((self.root / "raw" / (sources.sha(first) + ".csv")).exists())
        first.write_text("a,b\n1,2\n")
        with (
            patch.object(replay, "ROOT", self.root),
            patch("sys.argv", ["replay", str(manifest)]),
        ):
            for _ in range(2):
                replay.main()
                self.assertEqual(
                    sources.sha(self.root / original["file"]), original["sha256"]
                )
                self.assertEqual(
                    json.loads((self.root / "batches/example.json").read_text()),
                    current,
                )

    def test_live_validation_and_archival_freshness(self):
        from datetime import datetime, timezone

        service = Service(self.root)
        feed = self.root / "live.json"
        teams = {"home": {"id": 1}, "away": {"id": 2}}
        game = dict(
            gamePk=3,
            metaData=dict(
                timeStamp=datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            ),
            gameData=dict(
                teams=teams,
                status=dict(abstractGameState="Live", detailedState="In Progress"),
            ),
            liveData=dict(
                linescore=dict(teams={side: {"runs": 0} for side in teams}),
                boxscore=dict(
                    teams={
                        side: dict(team=team, players={})
                        for side, team in teams.items()
                    }
                ),
            ),
        )
        sources.write_json(feed, game)
        accepted = sources.acquire(
            self.root,
            "live-3",
            feed.as_uri(),
            "json",
            attributes=dict(acquisition_method="local_file"),
        )
        self.assertEqual(service.get_live_game(3)["status"], "stale")
        self.assertEqual(service.get_live_game(3)["data_kind"], "archived")
        for invalid in ({}, dict(game, gamePk=4), dict(game, liveData={})):
            sources.write_json(feed, invalid)
            self.assertEqual(
                sources.acquire(
                    self.root, "live-3", feed.as_uri(), "json", refresh=True
                )["status"],
                "schema_rejection",
            )
            self.assertEqual(
                json.loads((self.root / "batches/live-3.json").read_text()), accepted
            )
        (self.root / accepted["file"]).write_text("{")
        self.assertEqual(service.get_live_game(3)["status"], "unavailable")

    def test_daily_schedule_checks_count_date_and_identity_before_promotion(self):
        day = "2025-03-18"
        game = dict(
            gamePk=123,
            gameDate=day + "T12:00:00Z",
            officialDate=day,
            status=dict(detailedState="Final"),
            teams=dict(home=dict(team=dict(id=1)), away=dict(team=dict(id=2))),
        )
        feed = self.root / "schedule.json"
        schedule = dict(totalGames=1, dates=[dict(date=day, games=[game])])
        sources.write_json(feed, schedule)
        key = "current-schedule-" + day
        accepted = sources.acquire(self.root, key, feed.as_uri(), "json")
        for bad in (
            {},
            dict(schedule, totalGames=0),
            dict(schedule, dates=[dict(date="2025-03-19", games=[game])]),
            dict(schedule, dates=[dict(date=day, games=[dict(game, teams={})])]),
        ):
            sources.write_json(feed, bad)
            self.assertEqual(
                sources.acquire(self.root, key, feed.as_uri(), "json", refresh=True)[
                    "status"
                ],
                "schema_rejection",
            )
        self.assertEqual(
            json.loads((self.root / "batches" / (key + ".json")).read_text()), accepted
        )
        self.assertEqual(
            Service(self.root).get_current_schedule(day)["games"][0]["game_pk"], 123
        )

    def test_partition_requires_compatible_normalizer(self):
        from ingestion.database import backfill

        receipt = dict(key="retrosheet-2025", sha256="sha")
        sources.write_json(
            backfill.partition(self.root, receipt) / "manifest.json",
            dict(normalizer="old", files={}),
        )
        with patch.object(backfill.ingest, "import_file") as normalize:
            backfill.restore(None, self.root, receipt)
        normalize.assert_called_once_with(None, self.root, receipt)

    def test_finality_across_years_uses_completed_regular_games(self):
        def game(pk, day, status):
            return dict(
                gamePk=pk,
                officialDate=day,
                gameType="R",
                status=dict(abstractGameState="Final", detailedState=status),
            )

        for year, games in [
            (
                2024,
                [game(1, "2024-09-29", "Final"), game(2, "2024-09-30", "Postponed")],
            ),
            (
                2025,
                [
                    game(3, "2025-03-18", "Completed Early"),
                    game(4, "2025-03-19", "Cancelled"),
                ],
            ),
        ]:
            file = f"{year}.json"
            sources.write_json(self.root / file, dict(dates=[dict(games=games)]))
            sources.write_json(
                self.root / "batches" / f"schedule-{year}.json", dict(file=file)
            )
        with (
            patch.object(finality, "ROOT", self.root),
            patch.object(finality, "acquire", return_value={"file": "ok"}) as fetch,
            patch.object(finality.time, "sleep"),
            patch("sys.argv", ["finality", "2024-09-29", "2025-03-19"]),
            self.assertRaises(SystemExit) as stop,
        ):
            finality.main()
        self.assertFalse(stop.exception.code)
        self.assertEqual(
            [c.args[1] for c in fetch.call_args_list], ["final-1", "final-3"]
        )

    def test_incomplete_final_feed_cannot_replace_a_received_final_play(self):
        feed = self.root / "feed.json"
        final = dict(
            gamePk=1,
            gameData={"status": {"abstractGameState": "Final"}},
            liveData={
                "plays": {
                    "currentPlay": {
                        "about": {"isComplete": True, "endTime": "2025-03-19T00:00:00Z"}
                    }
                }
            },
        )
        sources.write_json(feed, final)
        accepted = sources.acquire(self.root, "final-1", feed.as_uri(), "json")
        end, upper, basis = sources.final_observation(final, "1", accepted)
        self.assertEqual(upper, accepted["retrieved"])
        self.assertEqual(basis, "receipt_observation")
        self.assertNotEqual(end, upper)
        final["metaData"] = {"timeStamp": "20250321_040000"}
        archive = "https://statsapi.mlb.com/api/v1.1/game/1/feed/live?timecode="
        _, upper, basis = sources.final_observation(
            final, "1", {"url": archive + "20250321_235959"}
        )
        self.assertEqual(upper.isoformat(), "2025-03-21T23:59:59+00:00")
        self.assertEqual(basis, "mlb_timecode")
        with self.assertRaisesRegex(ValueError, "timecode"):
            sources.final_observation(final, "1", {"url": archive + "20250319_235959"})
        final["liveData"]["plays"]["currentPlay"] = {}
        sources.write_json(feed, final)
        invalid = sources.acquire(
            self.root, "final-1", feed.as_uri(), "json", refresh=True
        )
        self.assertEqual(invalid["status"], "schema_rejection")
        self.assertEqual(
            json.loads((self.root / "batches/final-1.json").read_text()), accepted
        )

    def test_tracking_season_refresh_includes_the_schedule(self):
        sources.write_json(
            self.root / "schedule.json",
            dict(
                dates=[
                    dict(
                        games=[
                            dict(
                                gameType="R",
                                officialDate="2025-03-18",
                                status=dict(detailedState="Final"),
                            )
                        ]
                    )
                ]
            ),
        )
        with (
            patch.object(sources, "ROOT", self.root),
            patch.object(
                sources,
                "acquire",
                return_value={"file": "schedule.json", "status": "rows_downloaded"},
            ) as fetch,
            patch.object(sources.time, "sleep"),
            patch("sys.argv", ["sources", "--tracking-season", "2025", "--refresh"]),
            self.assertRaises(SystemExit) as stop,
        ):
            sources.main()
        self.assertEqual(stop.exception.code, 0)
        self.assertEqual(
            [(c.args[1], c.kwargs["refresh"]) for c in fetch.call_args_list],
            [("schedule-2025", True), ("savant-2025-03-18", True)],
        )

    def test_tracking_refresh_shares_build_validation(self):
        path = self.root / "tracking.csv"
        header = "game_pk,at_bat_number,pitch_number,inning_topbot,events,pitch_type,description,release_speed,launch_speed\n"

        def receipt(line):
            path.write_text(header + line + ",Bot,single,SL,hit_into_play,90,100\n")
            return dict(
                key="savant-2025-03-18", file=path.name, sha256=sources.sha(path)
            )

        version = build(self.root, [receipt("1,1,1")])
        publish(self.root, version)
        methods = Service(self.root).describe_capabilities()["methods"]
        self.assertEqual(methods["tracking"], [])
        for line in (",1,1", "1,,1", "1,1,"):
            with (
                self.subTest(line=line),
                self.assertRaisesRegex(ValueError, "missing pitch keys"),
            ):
                refresh(self.root, [receipt(line)])
        self.assertEqual(active(self.root)[1], version)
        corrected = receipt("2,1,1")
        replacement = refresh(self.root, [corrected])
        publish(self.root, replacement)
        _, db = open_version(self.root)
        with db:
            self.assertEqual(
                db.execute("select game_pk from tracking.pitches").fetchall(), [("2",)]
            )
            stored = db.execute("select manifest from meta.import_batches").fetchone()[
                0
            ]
            self.assertEqual(json.loads(stored), corrected)
