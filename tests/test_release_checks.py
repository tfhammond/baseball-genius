"""Offline release checks with deliberately small, labeled fixtures."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import duckdb

from ingestion.database.snapshots import PACKAGE
from ingestion.reports import verify_tracking


class ReleaseChecks(unittest.TestCase):
    def test_source_and_designated_sides_with_reordered_schedule(self):
        with duckdb.connect() as db:
            db.execute((PACKAGE / "schema.sql").read_text())
            db.execute("""
                create table core.games as select 'fixture' as gid,'20200729' as date,0 as number,
                    'A' as hometeam,'B' as visteam,4 as hruns,2 as vruns,'regular' as gametype,
                    true as htbf,2020 as season,null::varchar as suspend,'fixture' as batch;
                insert into core.games select * replace ('unmapped' as gid,'20200730' as date) from core.games;
                create table stats.team_game as select 'fixture' as gid,'A' as team,'value' as stattype,1 as win,0 as loss,0 as tie;
                insert into core.schedule values('123','2020-07-29','B','A',2,4,1,'schedule-fixture')
            """)
            for statement in (PACKAGE / "views.sql").read_text().split(";")[:2]:
                db.execute(statement)
            self.assertEqual(
                db.execute(
                    "select team,source_vishome,vishome,b_r from core.team_games where gid='fixture' order by team"
                ).fetchall(),
                [("A", "h", "v", 4), ("B", "v", "h", 2)],
            )
            self.assertEqual(
                db.execute(
                    "select count(vishome) from core.team_games where gid='unmapped'"
                ).fetchone(),
                (0,),
            )

    def test_pitcher_earned_runs_can_differ_from_team_earned_runs(self):
        with duckdb.connect() as db:
            db.execute((PACKAGE / "schema.sql").read_text())
            db.execute("""
                create table stats.team_game as select 'f' as gid,'X' as team,'value' as stattype,'fixture' as batch,
                    0 as b_h,0 as b_ab,0 as b_pa,27 as p_ipouts,40 as p_bfp,8 as p_er;
                create table stats.batting_game as select * from stats.team_game;
                create table stats.pitching_game as select * replace (15 as p_ipouts,22 as p_bfp,5 as p_er) from stats.team_game;
                insert into stats.pitching_game select * replace (12 as p_ipouts,18 as p_bfp,5 as p_er) from stats.team_game;
            """)
            sql = next(
                s
                for s in (PACKAGE / "views.sql").read_text().split(";")
                if "CREATE TABLE meta.player_box_coverage" in s
            )
            db.execute(sql)
            self.assertEqual(
                db.execute("select pitching from meta.player_box_coverage").fetchone(),
                (True,),
            )

    def test_tracking_verifier_fails_when_a_pinned_team_disappears(self):
        with tempfile.TemporaryDirectory() as tmp, duckdb.connect() as db:
            root = Path(tmp)
            (root / "reports").mkdir()
            day = "2025-09-28"
            (root / "reports/tracking-baseline.json").write_text(
                json.dumps({day: ["fixture/X"]})
            )
            (root / "tracking.csv").write_text(
                "game_pk,inning_topbot,pitch_type,description,release_speed\n"
            )
            db.execute((PACKAGE / "schema.sql").read_text())
            db.execute(
                "insert into meta.import_batches values(?,?,?)",
                [
                    "savant-" + day,
                    "test",
                    json.dumps(dict(file="tracking.csv", sha256="test")),
                ],
            )
            db.execute("""create table core.team_games as select 'fixture' as gid,'1' as game_pk,'h' as vishome,'X' as team,
                         2025 as season,date '2025-09-28' as official_date,'regular' as gametype;
                         create table core.team_seasons as select 'X' as teamIDretro,'X' as teamID,2025 as yearID""")
            incomplete = dict(
                analysis="unavailable",
                reasons=["incomplete_tracking_scope"],
                sample=dict(count=1),
                rows=[
                    dict(
                        cells={
                            k: dict(value=None)
                            for k in ("physical_pitches", "velocity_mph")
                        }
                    )
                ],
            )
            with (
                patch.object(verify_tracking, "DOCS", root),
                patch.object(
                    verify_tracking.Service, "query_stats", return_value=incomplete
                ),
            ):
                with self.assertRaisesRegex(AssertionError, "fixture/X"):
                    verify_tracking.verify_day(root, day, "0" * 32, db)
                (root / "reports/tracking-baseline.json").write_text("{}")
                verify_tracking.verify_day(root, day, "0" * 32, db)
                self.assertEqual(
                    json.loads(
                        (root / ("reports/tracking-" + day + ".json")).read_text()
                    )["sides"][0]["status"],
                    "unavailable",
                )

    def test_cli_and_django_resolve_project_dotenv_from_another_cwd(self):
        project = PACKAGE.parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            # Resolve first: the temp directory is behind a symlink on macOS.
            root = Path(tmp).resolve() / "checkout"
            config = root / "config"
            config.mkdir(parents=True)
            for file in ("__init__.py", "environment.py", "settings.py"):
                shutil.copyfile(project / "config" / file, config / file)
            (root / ".env").write_text(
                "INGESTION_DATA=fixture-storage\nDJANGO_SECRET_KEY=fixture\nDATABASE_URL=postgres://fixture@localhost/fixture\n"
            )
            env = dict(
                os.environ, PYTHONPATH=os.pathsep.join((str(root), str(project)))
            )
            env.pop("INGESTION_DATA", None)
            script = "from config.settings import INGESTION_DATA; from ingestion.acquisition.sources import ROOT; print(INGESTION_DATA == ROOT, ROOT)"
            expected = root / "fixture-storage"
            observed = subprocess.check_output(
                [sys.executable, "-c", script], env=env, cwd=tmp, text=True
            )
            self.assertEqual(observed.strip(), f"True {expected}")
