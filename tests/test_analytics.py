import shutil
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from ingestion.acquisition.sources import lahman_urls, sha
from ingestion.database.snapshots import active, adopt, build, path_for, publish
from ingestion.queries.metrics import BATTING, PITCHING, reduce_cells
from ingestion.queries.service import Service


class Metrics(unittest.TestCase):
    def test_missing_unit_and_known_empty_population(self):
        cell = reduce_cells([], BATTING, ["ab"], ["ab"], 1, observed=True)["ab"]
        self.assertEqual(
            [
                cell["value"],
                cell["components"]["ab"],
                cell["missing"]["ab"],
                cell["observed"]["components"]["ab"],
            ],
            [None] * 4,
        )
        cell = reduce_cells([], BATTING, ["ab"], ["ab"])["ab"]
        self.assertEqual(
            [cell["value"], cell["components"]["ab"], cell["missing"]["ab"]], [0, 0, 0]
        )

    def test_nulls(self):
        rows = [dict(h=2, ab=4, hr=1), dict(h=1, ab=4, hr=None)]
        c = reduce_cells(rows, BATTING, ["ba", "hr"], rows[0])
        self.assertEqual(c["ba"]["value"], 0.375)
        self.assertEqual(c["hr"]["status"], "incomplete")

    def test_integer_outs(self):
        c = reduce_cells([dict(outs=17, er=2)], PITCHING, ["era"], ["outs", "er"])
        self.assertEqual(c["era"]["value"], 54 / 17)


class Publication(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "batting.csv"
        shutil.copy(Path(__file__).parent / "fixtures/synthetic-batting.csv", self.path)
        self.service = Service(self.root)
        self.first = self.build()
        publish(self.root, self.first)
        self.request = dict(
            contract_version="1",
            domain="batting",
            metrics=["slg", "obp", "hr"],
            subjects=[dict(type="player", id="sample")],
            competition_scope="NL",
            window=dict(type="season_range", start=2000, end=2000),
        )

    def build(self):
        return build(
            self.root,
            # Model the entire upstream release for this fictional league.
            [
                dict(
                    key="lahman-Batting",
                    sha256=sha(self.path),
                    file=self.path.name,
                    url=lahman_urls("Batting")[0],
                )
            ],
        )

    def test_pooled_stints_and_walk_only(self):
        a = self.service.query_stats(self.request)
        self.assertEqual(a["sample"]["count"], 2)
        self.assertEqual(a["rows"][0]["cells"]["slg"]["value"], 1)
        self.request["subjects"][0]["id"] = "walk"
        c = self.service.query_stats(self.request)["rows"][0]["cells"]
        self.assertEqual([c[k]["value"] for k in ("hr", "slg", "obp")], [0, None, 1])

    def test_adopt_an_external_or_preinstalled_snapshot(self):
        file = path_for(self.root, self.first)
        checksum = sha(file)
        for preinstalled in (False, True):
            root = self.root / str(preinstalled)
            target = path_for(root, self.first)
            if preinstalled:
                target.parent.mkdir(parents=True)
                shutil.copyfile(file, target)
            with self.assertRaisesRegex(ValueError, "checksum"):
                adopt(root, self.first, "0" * 64, file)
            with self.assertRaisesRegex(ValueError, "embedded"):
                adopt(root, "a" * 32, checksum, file)
            self.assertEqual(active(root), (0, None))
            source = None if preinstalled else file
            adopt(root, self.first, checksum, source)
            adopt(root, self.first, checksum)
            self.assertEqual(active(root), (1, self.first))
            self.assertEqual(
                Service(root).query_stats(self.request)["rows"],
                self.service.query_stats(self.request)["rows"],
            )

    def test_synthetic_and_mixed_sources_are_labeled_in_evidence(self):
        batting = dict(
            key="lahman-Batting",
            file=self.path.name,
            sha256=sha(self.path),
            synthetic=True,
            acquisition_method="local_file",
        )
        people = self.root / "people.csv"
        people.write_text(
            "playerID,nameFirst,nameLast,retroID,nameGiven,birthDate,bats,throws\nsample,Test,Player,test,,2000-01-01,R,R\n"
        )
        identity = dict(key="lahman-People", file=people.name, sha256=sha(people))
        for receipts, kind in (
            ([batting], "synthetic"),
            ([batting, identity], "mixed"),
        ):
            publish(self.root, build(self.root, receipts))
            result = self.service.query_stats(
                dict(self.request, coverage_policy="observed")
            )
            self.assertIsNotNone(result["rows"][0]["cells"]["slg"]["observed"]["value"])
            self.assertEqual(result["data_kind"], kind)
            self.assertEqual(
                result["provenance"]["contributing_batches"]["lahman-Batting"],
                "synthetic",
            )
            self.assertEqual(
                result,
                self.service.get_analysis_evidence(result["analysis_id"])["result"],
            )

    def test_partial_snapshot_metrics_and_coverage_report(self):
        from ingestion.reports import coverage

        caps = self.service.describe_capabilities()
        self.assertIn("slg", caps["domains"]["batting"])
        for metric in ("pa", "so"):
            self.assertNotIn(metric, caps["domains"]["batting"])
        docs = self.root / "docs"
        (docs / "reports").mkdir(parents=True)
        with (
            patch.object(coverage, "ROOT", self.root),
            patch.object(coverage, "DOCS", docs),
        ):
            coverage.main()
        report = json.loads((docs / "reports/coverage-details.json").read_text())
        self.assertEqual(report["tracking"]["status"], "unavailable")
        self.assertEqual(report["game_coverage"], "unavailable")
        self.assertIn("Lahman batting contains", (docs / "coverage.md").read_text())

    def test_known_player_without_pitching_rows_requires_fact_coverage(self):
        people = self.root / "people.csv"
        people.write_text(
            "playerID,nameFirst,nameLast,retroID,nameGiven,birthDate,bats,throws\nbatter,Test,Batter,test,,1980-01-01,R,R\n"
        )
        pitching = self.root / "pitching.csv"
        pitching.write_text(
            "playerID,yearID,stint,teamID,lgID,IPouts,ER\npitcher,2000,1,A,NL,6,1\n"
        )
        identity = dict(key="lahman-People", file=people.name, sha256=sha(people))
        fact = dict(key="lahman-Pitching", file=pitching.name, sha256=sha(pitching))
        req = dict(
            self.request,
            subjects=[dict(type="player", id="batter")],
            domain="pitching",
            metrics=["outs", "era"],
        )
        for receipts, reason in (
            ([identity], "missing_dataset"),
            ([identity, fact], "unverified_player_stints"),
        ):
            publish(self.root, build(self.root, receipts))
            output = self.service.query_stats(req)
            self.assertEqual(output["analysis"], "unavailable")
            self.assertIn(reason, output["reasons"])
        # The fictional league's complete season inventory establishes a known absence.
        publish(
            self.root,
            build(self.root, [identity, dict(fact, url=lahman_urls("Pitching")[0])]),
        )
        output = self.service.query_stats(req)
        self.assertEqual(output["sample"]["state"], "known-empty")
        self.assertEqual(output["rows"][0]["cells"]["outs"]["value"], 0)
        self.assertEqual(output["rows"][0]["cells"]["era"]["status"], "undefined")

    def test_source_correction_stale_publish_rollback_and_saved_evidence(self):
        prior = self.service.query_stats(self.request)
        candidate = self.build()
        self.path.write_text(
            self.path.read_text().replace(
                "sample,2000,2,B,NL,3", "sample,2000,2,B,NL,7"
            )
        )
        corrected = self.build()
        publish(self.root, corrected)
        self.assertEqual(
            self.service.query_stats(self.request)["rows"][0]["cells"]["slg"]["value"],
            0.5,
        )
        with self.assertRaisesRegex(ValueError, "stale"):
            publish(self.root, candidate)
        pinned = self.service.query_stats(dict(self.request, snapshot_id=self.first))
        self.assertEqual(prior["rows"], pinned["rows"])
        self.assertEqual(
            self.service.get_analysis_evidence(prior["analysis_id"])["result"], prior
        )
        publish(self.root, self.first, rollback=True)
        self.assertEqual(active(self.root)[1], self.first)

    def test_invalid_candidate(self):
        # Match the checked-out fixture's line ending. WSL can append LF to a
        # CRLF checkout on /mnt/c, which DuckDB's CSV sniffer rejects.
        newline = b"\r\n" if b"\r\n" in self.path.read_bytes() else b"\n"
        with self.path.open("ab") as f:
            f.write(b"sample,2000,2,B,NL,7,0,0,0,0,0,0,0" + newline)
        with self.assertRaisesRegex(ValueError, "conflicting key"):
            self.build()
        self.assertEqual(active(self.root)[1], self.first)

    def test_local_excerpt_supports_observed_stints_and_withholds_a_leaderboard(self):
        path = Path(__file__).parent / "fixtures/lahman-bader-2025.csv"
        shifted = self.root / "excerpt.csv"
        shutil.copy(path, shifted)
        version = build(
            self.root,
            [
                dict(
                    key="lahman-Batting",
                    file=shifted.name,
                    sha256=sha(shifted),
                    acquisition_method="local_file",
                )
            ],
        )
        publish(self.root, version)
        individual = dict(
            self.request,
            subjects=[dict(type="player", id="baderha01")],
            window=dict(type="season_range", start=2025, end=2025),
            competition_scope="AL+NL",
            coverage_policy="observed",
        )
        result = self.service.query_stats(individual)
        self.assertEqual(result["sample"]["count"], 2)
        self.assertIsNone(result["rows"][0]["cells"]["slg"]["value"])
        self.assertEqual(
            result["rows"][0]["cells"]["slg"]["observed"]["value"], 201 / 448
        )
        # The fixture player has an AL stint and an NL stint. A one-league scope
        # must say rows were left out and must not return a total as valid.
        for league, other in (("AL", "NL"), ("NL", "AL")):
            with self.subTest(scope=league):
                scoped = self.service.query_stats(
                    dict(individual, competition_scope=league, metrics=["hr"])
                )
                self.assertIn("stints_outside_scope", scoped["reasons"])
                self.assertEqual(scoped["sample"]["count"], 1)
                cell = scoped["rows"][0]["cells"]["hr"]
                self.assertEqual(cell["status"], "incomplete")
                self.assertIsNone(cell["value"])
        self.assertNotIn("stints_outside_scope", result["reasons"])
        ranking = self.service.query_stats(
            dict(
                individual,
                subjects=[dict(type="league", id="NL")],
                competition_scope="NL",
                group_by=["player"],
                metrics=["slg"],
            )
        )
        self.assertEqual(ranking["analysis"], "unavailable")
        self.assertEqual(ranking["rows"], [])
        self.assertIn("unresolved_ranking_population", ranking["reasons"])

    def test_leaderboard_missing_sort_or_qualification_column(self):
        request = dict(
            self.request, subjects=[dict(type="league", id="NL")], group_by=["player"]
        )
        for options in (
            dict(metrics=["so"]),
            dict(metrics=["hr"], qualification=dict(metric="so", minimum=1)),
        ):
            with self.subTest(options=options):
                ranking = self.service.query_stats(dict(request, **options))
                self.assertEqual(ranking["rows"], [])
                self.assertIn("unsupported_ranking_metric", ranking["reasons"])

    def test_no_op_rollback_protects_previous_distinct_version(self):
        from ingestion.database.snapshots import retire

        second = self.build()
        publish(self.root, second)
        before = active(self.root)
        publish(self.root, second, rollback=True)
        self.assertEqual(before, active(self.root))
        with self.assertRaisesRegex(ValueError, "previous"):
            retire(self.root, self.first)

    def test_validation_and_cancellation(self):
        with self.assertRaises(ValueError):
            self.service.query_stats(dict(self.request, sql="select 1"))
        with self.assertRaises(ValueError):
            self.service.query_stats(
                dict(self.request, event_filters={"pitcher_hand": "L"})
            )
        cancel = threading.Event()
        cancel.set()
        self.assertEqual(
            self.service.query_stats(self.request, cancel=cancel)["delivery"],
            "cancelled",
        )
        self.assertEqual(self.service.query_stats(self.request)["analysis"], "complete")

    def test_queued_pin_survives_publish_and_saved_result_survives_retirement(self):
        from ingestion.database.snapshots import pin, retire

        result = self.service.query_stats(self.request)
        with pin(self.root, self.first):
            publish(self.root, self.build())
            publish(self.root, self.build())
            with self.assertRaisesRegex(ValueError, "leased"):
                retire(self.root, self.first)
            self.assertEqual(
                self.service.query_stats(dict(self.request, snapshot_id=self.first))[
                    "rows"
                ],
                result["rows"],
            )
        retire(self.root, self.first)
        self.assertEqual(
            self.service.get_analysis_evidence(result["analysis_id"])["result"], result
        )
        unavailable = self.service.query_stats(
            dict(self.request, snapshot_id=self.first)
        )
        self.assertEqual(unavailable["analysis"], "unavailable")
        self.assertEqual(unavailable["reasons"], ["snapshot_unavailable"])

    def test_interrupt_long_query_then_reuse_worker(self):
        import duckdb

        self.service.timeout = 0.05
        with self.assertRaises((TimeoutError, duckdb.InterruptException)):
            with self.service.connection() as (_, db):
                db.execute("select sum(sqrt(i)) from range(1000000000) t(i)").fetchone()
        self.service.timeout = 20
        self.assertEqual(
            self.service.query_stats(self.request)["delivery"], "completed"
        )

    def test_rebuild_and_remove_obsolete_stint(self):
        first = self.service.query_stats(self.request)
        publish(self.root, self.build())
        replay = self.service.query_stats(self.request)
        self.assertEqual(replay["sample"]["digest"], first["sample"]["digest"])
        self.assertEqual(replay["rows"], first["rows"])
        self.path.write_text(
            "\n".join(
                line
                for line in self.path.read_text().splitlines()
                if not line.startswith("sample,2000,2,")
            )
            + "\n"
        )
        publish(self.root, self.build())
        revised = self.service.query_stats(self.request)
        self.assertEqual(revised["sample"]["count"], 1)
        self.assertEqual(revised["rows"][0]["cells"]["slg"]["value"], 4)
