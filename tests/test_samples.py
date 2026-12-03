"""Synthetic game and pitch ledgers with hand-computed expectations."""

import copy
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import duckdb

from ingestion.acquisition.sources import lahman_urls
from ingestion.database.snapshots import PACKAGE
from ingestion.queries.service import Service


class Ledger(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.service = Service(Path(temp.name))
        self.db = duckdb.connect()
        self.addCleanup(self.db.close)

        @contextmanager
        def connection(_=None):
            yield "0" * 32, self.db

        self.service.connection = connection
        self.db.execute((PACKAGE / "schema.sql").read_text())
        self.db.execute("""
        create table core.team_games(gid varchar,team varchar,vishome varchar,official_date date,number int,
         last_play_end timestamptz,resumed_completion_date date,game_pk varchar,season int,gametype varchar);
        insert into core.team_games values
         ('one','X','h','2025-04-01',0,'2025-04-10',null,'1',2025,'regular'),
         ('two','X','v','2025-04-02',0,'2025-04-02',null,'2',2025,'regular'),
         ('three','X','h','2025-04-03',0,'2025-04-03',null,'3',2025,'regular'),
         ('four','X','v','2025-04-04',0,'2025-04-04',null,'4',2025,'regular');
        alter table core.team_games add column final_by timestamptz;
        alter table core.team_games add column source_vishome varchar;
        update core.team_games set final_by=last_play_end, source_vishome=vishome;
        alter table core.team_games add column batch varchar default 'synthetic';
        create table core.team_seasons as select 2025 as yearID,'X' as teamIDretro,'X' as teamID,'NL' as lgID;
        create table meta.season_team_coverage as select 2025 as season,'X' as team,'NL' as lgID,true as verified;
        create table core.game_source_ids as select gid,game_pk from core.team_games;
        insert into core.schedule select game_pk,official_date,'X','Y',2,1,1,'synthetic' from core.team_games;
        create table meta.game_coverage as select gid,team,true as reconciled from core.team_games;
        create table meta.event_component_coverage as select gid,team,true as bb from core.team_games;
        create table stats.batting_events as select gid,team as batteam,'synthetic' as batch,1 as pn,
          1 as ab,1 as single,0 as double,0 as triple,0 as hr,'L' as pithand from core.team_games;
        """)
        self.request = dict(
            contract_version="1",
            domain="batting",
            competition_scope="NL",
            metrics=["slg"],
            subjects=[dict(type="team", id="X")],
            event_filters=dict(pitcher_hand="L"),
            window=dict(
                type="last_n_team_games",
                season=2025,
                n=2,
                as_of="2025-04-05",
                cutoff_mode="completed_games_by_end_of_date",
            ),
        )

    def sample(self, **changes):
        r = self.service.query_stats(dict(self.request, **changes))
        return r, [
            g["gid"]
            for g in self.service.get_analysis_evidence(r["analysis_id"])["membership"]
        ]

    def test_missing_pbp_does_not_replace_game(self):
        self.db.execute("delete from meta.game_coverage where gid='three'")
        r, ids = self.sample()
        self.assertEqual(ids, ["four", "three"])
        self.assertIsNone(r["rows"][0]["cells"]["slg"]["value"])
        self.assertEqual(r["sample"]["state"], "known-nonempty")

    def test_matching_schedule_excerpt_cannot_prove_a_team_population(self):
        self.db.execute("update meta.season_team_coverage set verified=false")
        r, ids = self.sample()
        self.assertEqual(ids, ["four", "three"])
        self.assertEqual(r["sample"]["state"], "unresolved")
        self.assertIn("schedule_unreconciled", r["reasons"])
        self.assertIsNone(r["rows"][0]["cells"]["slg"]["value"])

    def test_benchmark_requires_its_own_league_inventory(self):
        self.db.execute(
            "insert into meta.import_batches values('lahman-Teams','test',json_object('url',?))",
            [lahman_urls("Teams")[0]],
        )
        self.db.execute("""insert into core.team_seasons values(2025,'Y','Y','AL');
            insert into meta.season_team_coverage values(2025,'Y','AL',false)""")
        r, _ = self.sample(
            benchmark=dict(
                league_id="AL",
                exclude_subject=True,
                window_mode="anchor_subject_same_dates",
            )
        )
        self.assertEqual(r["analysis"], "partial")
        self.assertEqual(r["sample"]["state"], "known-nonempty")
        self.assertEqual(r["rows"][0]["cells"]["slg"]["value"], 1)
        self.assertIsNone(r["rows"][1]["cells"]["slg"]["value"])
        self.assertIn("benchmark_population_unverified", r["reasons"])

    def test_filter_order_and_short_window(self):
        # At April 10 game one has completed; before then only one home game qualifies.
        r, ids = self.sample(game_filters={"location": "home"})
        self.assertEqual(ids, ["three"])
        self.assertEqual(r["analysis"], "complete")
        self.request["window"]["as_of"] = "2025-04-10"
        self.assertEqual(
            self.sample(game_filters={"location": "home"})[1], ["three", "one"]
        )
        self.assertEqual(
            self.sample(within_window_game_filters={"location": "home"})[1], ["three"]
        )

    def test_location_applies_to_benchmark_membership_and_totals(self):
        self.db.execute(
            "insert into meta.import_batches values('lahman-Teams','test',json_object('url',?))",
            [lahman_urls("Teams")[0]],
        )
        self.db.execute("""insert into core.team_seasons values(2025,'Y','Y','NL');
            insert into meta.season_team_coverage values(2025,'Y','NL',true);
            insert into core.team_games select * replace ('Y' as team,case vishome when 'h' then 'v' else 'h' end as vishome)
                from core.team_games where team='X';
            insert into meta.game_coverage select gid,'Y',true from core.team_games where team='Y';
            insert into stats.batting_events select * replace ('Y' as batteam) from stats.batting_events;
        """)
        window = dict(
            type="date_range", season=2025, start="2025-04-01", end="2025-04-04"
        )
        bench = dict(
            league_id="NL",
            exclude_subject=True,
            window_mode="anchor_subject_same_dates",
        )
        for filter_key in ("game_filters", "within_window_game_filters"):
            r, _ = self.sample(
                window=window, benchmark=bench, **{filter_key: dict(location="home")}
            )
            evidence = self.service.get_analysis_evidence(r["analysis_id"])
            self.assertEqual([g["gid"] for g in evidence["comparison"]], ["two"])
            self.assertTrue(
                all(
                    g["vishome"] == "h"
                    for g in evidence["membership"] + evidence["comparison"]
                )
            )
            self.assertEqual(r["rows"][1]["cells"]["slg"]["components"]["ab"], 1)
        self.db.execute(
            "update core.team_games set final_by=null where team='Y' and gid='three'"
        )
        r, _ = self.sample(
            benchmark=bench, within_window_game_filters={"location": "home"}
        )
        self.assertEqual(r["benchmark"]["state"], "known-empty")
        self.db.execute(
            "update core.team_games set vishome=null where gid='two' and team='Y'"
        )
        r, _ = self.sample(
            window=window,
            benchmark=bench,
            within_window_game_filters=dict(location="home"),
        )
        self.assertEqual(r["analysis"], "partial")
        self.assertIn("unknown_designated_side", r["reasons"])

    def test_final_play_before_cutoff_and_final_observation_after_it(self):
        self.db.execute(
            "update core.team_games set final_by='2025-04-07' where gid='four'"
        )
        r, _ = self.sample()
        self.assertEqual(r["sample"]["state"], "unresolved")
        self.assertIsNone(r["rows"][0]["cells"]["slg"]["value"])
        self.request["window"]["as_of"] = "2025-04-07"
        self.assertEqual(self.sample()[0]["analysis"], "complete")

    def test_unknown_finality(self):
        self.db.execute("update core.team_games set final_by=null where gid='four'")
        r, ids = self.sample()
        self.assertIn("unknown_completion", r["reasons"])
        self.assertEqual(ids, ["four", "three"])

    def test_resolve_teams_and_players_from_independent_sources(self):
        self.db.execute(
            "alter table core.team_seasons add name varchar default 'Example Foxes'"
        )
        self.assertEqual(self.service.resolve_subjects("Foxes")[0]["id"], "X")
        self.db.execute("""drop table core.team_seasons;
            create table core.people as select 'p' as playerID,'Chris' as nameFirst,'Jones' as nameLast,
            'Christopher' as nameGiven""")
        self.assertEqual(self.service.resolve_subjects("Jones")[0]["id"], "p")

    def test_hand_edit(self):
        first, ids = self.sample()
        r, again = self.sample(
            event_filters={"pitcher_hand": "R"}, sample_ref=first["analysis_id"]
        )
        self.assertEqual(ids, again)
        self.assertEqual(r["rows"][0]["cells"]["slg"]["status"], "undefined")
        wrong = copy.deepcopy(self.request)
        wrong["window"]["n"] = 3
        with self.assertRaises(ValueError):
            self.service.query_stats(dict(wrong, sample_ref=first["analysis_id"]))

    def test_research_rejects_oversized_and_previously_unverified_references_from_the_header(
        self,
    ):
        for size, compiler, aid in [(501, 2, "a" * 32), (1, 1, "b" * 32)]:
            result = dict(
                analysis_id=aid,
                snapshot_id="0" * 32,
                compiler_version=compiler,
                sample=dict(grain="team_game", state="known-nonempty"),
            )
            self.service.evidence.save(
                result, [dict(gid="one", team="X")] * size, [], []
            )
            if compiler == 1:
                self.assertIn(
                    "coverage_notice", self.service.get_analysis_evidence(aid)
                )
            with (
                patch.object(
                    self.service.evidence, "read", wraps=self.service.evidence.read
                ) as read,
                self.assertRaises(ValueError),
            ):
                self.service.analyze_events(
                    dict(
                        contract_version="1",
                        template="runs_after_leadoff_walk",
                        sample_ref=aid,
                        include_intentional=True,
                    )
                )
            read.assert_called_once_with(aid, series=())

    def test_pitch_membership_and_overlap(self):
        self.db.execute("""
         create table tracking.pitches(batch varchar,game_pk varchar,at_bat_number int,pitch_number int,
         inning_topbot varchar,events varchar,pitch_type varchar,description varchar);
         insert into tracking.pitches values
         ('s','1',1,1,'Bot',null,'SL','foul'),('s','1',1,2,'Bot',null,'SL','foul'),
         ('s','1',1,3,'Bot',null,'SL','foul'),('s','1',1,4,'Bot',null,'CU','ball'),
         ('s','1',1,5,'Bot','home_run','FF','hit_into_play'),
         ('s','1',2,1,'Bot','single','SL','hit_into_play'),('s','1',3,1,'Bot','field_out','FF','hit_into_play');
         create table tracking.outcome_coverage as select 'one' as gid,'X' as team,true as reconciled;
        """)
        sql = next(
            s
            for s in (PACKAGE / "views.sql").read_text().split(";")
            if "CREATE TABLE tracking.plate_appearances" in s
        )
        self.db.execute(sql)

        def result(template, pitch):
            r = self.service.analyze_events(
                dict(
                    contract_version="1",
                    games=[["one", "X"]],
                    template=template,
                    pitch_type=pitch,
                    metrics=["tb", "ab"],
                )
            )
            return [r["rows"][0]["cells"][k]["value"] for k in ("tb", "ab")]

        self.assertEqual(result("contains_pitch", "SL"), [5, 2])
        self.assertEqual(result("ends_with_pitch", "SL"), [1, 1])
        self.assertEqual(result("contains_pitch", "CU"), [4, 1])
        for unknown in (None, "UN", ""):
            with self.subTest(unknown=unknown):
                self.db.execute(
                    "update tracking.pitches set pitch_type=? where at_bat_number=1 and pitch_number=2",
                    [unknown],
                )
                self.assertEqual(result("contains_pitch", "SL"), [5, 2])
                self.assertEqual(result("contains_pitch", "CH"), [None, None])
                self.assertEqual(result("ends_with_pitch", "SL"), [1, 1])
        self.db.execute(
            "update tracking.plate_appearances set terminal_type='UN' where at_bat_number=3"
        )
        self.assertEqual(result("ends_with_pitch", "SL"), [None, None])
        for action in ("automatic_ball", "automatic_strike"):
            self.db.execute(
                "update tracking.plate_appearances set description=? where at_bat_number=3",
                [action],
            )
            self.assertEqual(result("ends_with_pitch", "SL"), [1, 1])
        with (
            self.assertRaisesRegex(ValueError, "32"),
            patch.object(self.service, "connection", side_effect=AssertionError),
        ):
            self.service.analyze_events(
                dict(
                    contract_version="1",
                    games=[["one", "X"]],
                    template="ends_with_pitch",
                    pitch_type="SL",
                    metrics=["ab"] * 33,
                )
            )

    def test_walk_sequence_includes_non_pa_scoring_and_zero_run_halves(self):
        self.db.execute("""create table events.plays(batch varchar,gid varchar,batteam varchar,inning int,
         top_bot int,pn int,pa int,walk int,iw int,runs int);
         insert into events.plays values
         ('s','one','X',1,0,1,0,0,0,0),
         ('s','one','X',1,0,2,1,1,0,1),
         ('s','one','X',1,0,3,0,0,0,1),
         ('s','one','X',1,0,4,1,0,0,2),
         ('s','one','X',2,0,5,1,1,1,0),
         ('s','one','X',2,0,6,0,0,0,0)""")
        request = dict(
            contract_version="1",
            template="runs_after_leadoff_walk",
            games=[["one", "X"]],
            include_intentional=True,
        )
        result = self.service.analyze_events(request)
        self.assertEqual(result["sample"]["count"], 2)
        self.assertEqual(result["rows"][0]["cells"]["mean"]["value"], 1.5)
        no_ibb = self.service.analyze_events(dict(request, include_intentional=False))
        self.assertEqual(no_ibb["rows"][0]["cells"]["mean"]["value"], 3)
        self.db.execute("update events.plays set iw=null where pn=2")
        self.assertEqual(self.service.analyze_events(request)["analysis"], "complete")
        no_ibb = self.service.analyze_events(dict(request, include_intentional=False))
        self.assertIsNone(no_ibb["rows"][0]["cells"]["mean"]["value"])
        self.db.execute("update meta.event_component_coverage set bb=false")
        bad_walks = self.service.analyze_events(request)
        self.assertEqual(bad_walks["sample"]["state"], "unresolved")
        self.assertIsNone(bad_walks["rows"][0]["cells"]["qualifying_halves"]["value"])

    def test_tracking_gaps_and_budget_preserve_reusable_game_membership(self):
        self.db.execute("""create table tracking.pitches as select 's' as batch,'1' as game_pk,
            1 as at_bat_number,1 as pitch_number,'Bot' as inning_topbot,'UN' as pitch_type,
            'foul' as description,87.0 as release_speed;
            create table tracking.trace_coverage as select '1' as game_pk,'Bot' as inning_topbot,true as numbered;
            create table tracking.outcome_coverage as select 'one' as gid,'X' as team,true as reconciled;
            create table events.plays as select 's' as batch,'one' as gid,'X' as batteam,1 as inning,
            0 as top_bot,1 as pn,1 as pa,1 as walk,0 as iw,0 as runs""")
        request = dict(
            self.request,
            domain="tracking",
            metrics=["physical_pitches"],
            event_filters={"pitch_type": "SL"},
            window=dict(
                type="date_range", season=2025, start="2025-04-01", end="2025-04-01"
            ),
        )
        r = self.service.query_stats(request)
        self.assertIn("incomplete_tracking_scope", r["reasons"])
        self.assertIsNone(r["rows"][0]["cells"]["physical_pitches"]["value"])
        self.assertEqual(r["sample"]["state"], "known-nonempty")
        self.db.execute("delete from tracking.pitches")
        self.db.execute("update tracking.outcome_coverage set reconciled=false")
        missing = self.service.query_stats(request)
        with patch.object(
            self.service.evidence, "read", wraps=self.service.evidence.read
        ) as read:
            walk = self.service.analyze_events(
                dict(
                    contract_version="1",
                    template="runs_after_leadoff_walk",
                    sample_ref=missing["analysis_id"],
                    include_intentional=True,
                )
            )
        self.assertEqual(walk["rows"][0]["cells"]["qualifying_halves"]["value"], 1)
        self.assertEqual(
            [call.kwargs["series"] for call in read.call_args_list],
            [(), ("membership",)],
        )
        self.db.execute("""insert into tracking.pitches select 's','1',i,1,'Bot','SL','foul',87.0
                           from range(50001) pitches(i)""")
        with patch(
            "ingestion.queries.tracking.records",
            side_effect=AssertionError("pitch rows fetched"),
        ):
            over = self.service.query_stats(request)
        self.assertIn("tracking_action_limit", over["reasons"])
        self.assertEqual(
            over["rows"][0]["cells"]["physical_pitches"]["eligible_actions"], 50001
        )

    def test_zero_pa_lineup_appearance_and_pitching_only_row(self):
        self.db.execute("""create table stats.batting_game(gid varchar,id varchar,team varchar,b_lp int,
            b_pa int,dh varchar,ph varchar,pr varchar,stattype varchar);
            insert into stats.batting_game values('one','P','X',null,0,null,null,null,'value'),
            ('two','P','X',9,0,null,null,null,'value');
            create table stats.pitching_game as select 'one' as gid,'P' as id,'X' as team,1 as p_gs,'value' as stattype;
            create table stats.fielding_stints(gid varchar,id varchar,team varchar,d_pos int,stattype varchar)""")
        self.db.execute(
            next(
                s
                for s in (PACKAGE / "views.sql").read_text().split(";")
                if "CREATE TABLE core.player_game_participation" in s
            )
        )
        self.assertEqual(
            self.db.execute(
                "select gid,batting,pitching from core.player_game_participation order by gid"
            ).fetchall(),
            [("one", False, True), ("two", True, False)],
        )

    def test_known_empty_player_window_distinguishes_identity_and_missing_appearances(
        self,
    ):
        self.db.execute(
            "insert into meta.import_batches values('lahman-Teams','test',json_object('url',?))",
            [lahman_urls("Teams")[0]],
        )
        self.db.execute("""create table core.player_source_ids as select 'retrosheet' as provider,'p' as source_id,'lahman:P' as player_id;
           create table core.player_game_participation(gid varchar,id varchar,team varchar);
           create table core.games as select gid,season from core.team_games;
           create table core.rosters as select 'p' as id, 'X' as team, 'retrosheet-2025' as batch,1 as g;
           create table meta.player_box_coverage as select gid,team,true as batting from core.team_games;
           create table stats.batting_game(gid varchar,team varchar,id varchar,batch varchar,stattype varchar,
               b_lp int,b_seq int,b_ab int,b_h int,b_d int,b_t int,b_hr int)""")
        r = dict(
            self.request,
            subjects=[{"type": "player", "id": "P"}],
            metrics=["ab"],
            event_filters={},
            window=dict(
                type="date_range", season=2025, start="2025-01-01", end="2025-01-05"
            ),
        )
        empty = self.service.query_stats(r)
        self.assertEqual(empty["sample"]["state"], "known-empty")
        self.assertEqual(empty["rows"][0]["cells"]["ab"]["value"], 0)
        with self.assertRaisesRegex(ValueError, "unknown player"):
            self.service.query_stats(
                dict(r, subjects=[{"type": "player", "id": "missing"}])
            )
        r["window"].update(start="2025-04-01", end="2025-04-04")
        incomplete = self.service.query_stats(r)
        self.assertIn("incomplete_participation", incomplete["reasons"])
        self.assertIsNone(incomplete["rows"][0]["cells"]["ab"]["value"])

    def test_completed_tie_is_neither_win_nor_loss(self):
        self.db.execute("""create table stats.team_game(gid varchar,team varchar,batch varchar,stattype varchar,
              win int,loss int,tie int,b_r int,p_r int);
              insert into stats.team_game values ('two','X','synthetic','value',1,0,0,2,1),
              ('three','X','synthetic','value',0,0,1,1,1),('four','X','synthetic','value',0,1,0,0,1)""")
        request = dict(
            self.request,
            domain="team",
            metrics=["games", "wins", "losses", "ties"],
            event_filters={},
            window=dict(
                type="date_range", season=2025, start="2025-04-02", end="2025-04-04"
            ),
        )
        result = self.service.query_stats(request)
        self.assertEqual(
            [result["rows"][0]["cells"][k]["value"] for k in request["metrics"]],
            [3, 1, 1, 1],
        )
