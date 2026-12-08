"""GET /api/search/ and the partial name search behind it.

The Django side runs on the in-memory SQLite set up by tests/django_db.py.
The names come from a tiny in-memory DuckDB database with made-up people and
teams (illustrative rows, not real data), handed to the real query code by
replacing the service's connection, the same way tests/test_samples.py does.
The no-snapshot case uses the real snapshot catalog in an empty temporary
folder.
"""

import json
import sqlite3
import tempfile
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from tests.django_db import setUpModule, tearDownModule  # noqa: F401  (unittest module fixtures)

import duckdb  # noqa: E402
from django.contrib.auth import get_user_model  # noqa: E402
from django.test import Client, TestCase  # noqa: E402

from ingestion.queries.search import search_subjects  # noqa: E402
from ingestion.queries.service import Service  # noqa: E402

SNAPSHOT = "f" * 32
FIXTURE = """
create schema core;
create table core.people(playerID varchar, nameFirst varchar, nameLast varchar,
  nameGiven varchar, debut varchar, finalGame varchar);
insert into core.people values
  ('ohtansh01', 'Shohei', 'Ohtani', 'Shohei', '2018-03-29', '2025-09-28'),
  ('jonesch01', 'Chris', 'Jones', 'Christopher', '1990-04-01', '1995-09-30'),
  ('jonesch02', 'Chris', 'Jones', 'Christopher Lee', '2000-04-01', '2001-09-30'),
  ('jonesan01', 'Andy', 'Jones', 'Andrew', '2010-04-01', '2012-09-30'),
  ('penaca01', 'Carlos', 'Peña', 'Carlos Felipe', '2001-04-01', '2014-09-30'),
  ('fosteru01', 'Rube', 'Foster', 'Andrew', '1920-04-01', '1926-09-30'),
  ('delarru01', 'Rubby', 'De La Rosa', 'Rubby', '2012-04-01', '2020-09-30');
create table core.team_seasons(yearID int, teamID varchar, franchID varchar, name varchar);
insert into core.team_seasons values
  (2004, 'ANA', 'ANA', 'Anaheim Angels'),
  (2005, 'LAA', 'ANA', 'Los Angeles Angels of Anaheim'),
  (2016, 'LAA', 'ANA', 'Los Angeles Angels'),
  (2025, 'BOS', 'BOS', 'Boston Red Sox'),
  (1892, 'WAS', 'WAS', 'Washington Senators'),
  (1899, 'WAS', 'WAS', 'Washington Senators'),
  (2005, 'WAS', 'WSN', 'Washington Nationals'),
  (2025, 'WAS', 'WSN', 'Washington Nationals');
"""


def fixture_db(sql=FIXTURE):
    db = duckdb.connect()
    db.execute(sql)
    return db


def fake_connection(db):
    @contextmanager
    def connection(self, version=None):
        yield SNAPSHOT, db

    return connection


class SearchSubjects(TestCase):
    """The query layer: ranking, grouping, limits, missing tables, untrusted text."""

    def setUp(self):
        self.db = fixture_db()
        self.addCleanup(self.db.close)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.service = Service(Path(folder.name))
        self.service.connection = fake_connection(self.db).__get__(self.service)

    def ids(self, text, **options):
        return [m["id"] for m in search_subjects(self.service, text, **options)["matches"]]

    def test_partial_case_and_accent_insensitive(self):
        self.assertEqual(self.ids("ohtani"), ["ohtansh01"])
        self.assertEqual(self.ids("OHT"), ["ohtansh01"])
        self.assertEqual(self.ids("htan"), ["ohtansh01"])
        self.assertEqual(self.ids("pena"), ["penaca01"])
        self.assertEqual(self.ids("Peña"), ["penaca01"])

    def test_exact_before_word_start_before_partial(self):
        found = search_subjects(self.service, "Jones")["matches"]
        self.assertEqual([m["match"] for m in found], ["exact"] * 3)
        # Ties break on display name, then id.
        self.assertEqual([m["id"] for m in found], ["jonesan01", "jonesch01", "jonesch02"])
        found = search_subjects(self.service, "an")["matches"]
        ranks = [m["match"] for m in found]
        self.assertEqual(ranks, sorted(ranks, key=["exact", "word_start", "partial"].index))
        self.assertEqual(found[0]["match"], "word_start")

    def test_player_rank_rules(self):
        def rank(text):
            return {m["id"]: m["match"] for m in search_subjects(self.service, text)["matches"]}

        # exact: first, last, full or given name, or the ID, folded.
        self.assertEqual(rank("chris"), {"jonesch01": "exact", "jonesch02": "exact"})
        self.assertEqual(rank("de la rosa"), {"delarru01": "exact"})
        self.assertEqual(rank("SHOHEI OHTANI"), {"ohtansh01": "exact"})
        self.assertEqual(rank("andrew"), {"jonesan01": "exact", "fosteru01": "exact"})
        self.assertEqual(rank("OhtanSh01"), {"ohtansh01": "exact"})
        # word_start: any word of the full name starts with the text.
        self.assertEqual(rank("rosa"), {"delarru01": "word_start"})
        self.assertEqual(rank("la ro"), {"delarru01": "word_start"})
        self.assertEqual(rank("rub"), {"delarru01": "word_start", "fosteru01": "word_start"})
        # partial: inside a word.
        self.assertEqual(rank("osa"), {"delarru01": "partial"})

    def test_team_fields_do_not_depend_on_the_search_text(self):
        # LAA matched by its old name, its current name and its ID must look the same.
        def laa(text):
            found = search_subjects(self.service, text, kind="team")["matches"]
            return [{k: m[k] for k in ("name", "names", "first_year", "last_year")}
                    for m in found if m["id"] == "LAA"]

        expected = [dict(
            name="Los Angeles Angels",
            names=["Los Angeles Angels", "Los Angeles Angels of Anaheim"],
            first_year=2005,
            last_year=2016,
        )]
        for text in ("of anaheim", "Los Angeles Angels of Anaheim", "los angeles angels", "LAA"):
            with self.subTest(text=text):
                self.assertEqual(laa(text), expected)
        ranks = {m["id"]: m["match"] for m in
                 search_subjects(self.service, "Los Angeles Angels of Anaheim")["matches"]}
        self.assertEqual(ranks, {"LAA": "exact"})

    def test_team_is_one_row_per_team_id_with_all_its_names(self):
        found = search_subjects(self.service, "angels", kind="team")["matches"]
        self.assertEqual([m["id"] for m in found], ["ANA", "LAA"])
        laa = found[1]
        self.assertEqual(laa["name"], "Los Angeles Angels")  # the name in its latest season
        self.assertEqual(laa["names"], ["Los Angeles Angels", "Los Angeles Angels of Anaheim"])
        self.assertEqual((laa["first_year"], laa["last_year"]), (2005, 2016))
        self.assertEqual(self.ids("laa"), ["LAA"])

    def test_two_clubs_sharing_a_team_id_stay_apart(self):
        # The 1890s Senators and the Nationals both use teamID WAS; only franchID differs.
        def clubs(text):
            return [
                (m["id"], m["franchise_id"], m["name"], m["names"], m["first_year"], m["last_year"])
                for m in search_subjects(self.service, text, kind="team")["matches"]
            ]

        senators = ("WAS", "WAS", "Washington Senators", ["Washington Senators"], 1892, 1899)
        nationals = ("WAS", "WSN", "Washington Nationals", ["Washington Nationals"], 2005, 2025)
        self.assertEqual(clubs("Washington Senators"), [senators])
        self.assertEqual(clubs("nationals"), [nationals])
        self.assertEqual(clubs("washington"), [nationals, senators])
        self.assertEqual(clubs("WAS"), [nationals, senators])

    def test_snapshot_without_franchise_column_groups_by_team_id(self):
        db = fixture_db("""
            create schema core;
            create table core.people(playerID varchar, nameFirst varchar, nameLast varchar);
            create table core.team_seasons(yearID int, teamID varchar, name varchar);
            insert into core.team_seasons values
              (2004, 'ANA', 'Anaheim Angels'), (2016, 'LAA', 'Los Angeles Angels');
        """)
        self.addCleanup(db.close)
        self.service.connection = fake_connection(db).__get__(self.service)
        found = search_subjects(self.service, "angels", kind="team")["matches"]
        self.assertEqual([(m["id"], m["franchise_id"]) for m in found],
                         [("ANA", None), ("LAA", None)])

    def test_kind_filter_and_limit(self):
        self.assertEqual(self.ids("jones", kind="team"), [])
        self.assertEqual(self.ids("angels", kind="player"), [])
        result = search_subjects(self.service, "jones", limit=2)
        self.assertEqual(len(result["matches"]), 2)
        self.assertTrue(result["truncated"])
        self.assertFalse(search_subjects(self.service, "jones", limit=3)["truncated"])

    def test_same_input_same_output(self):
        self.assertEqual(
            search_subjects(self.service, "an"), search_subjects(self.service, "an")
        )

    def test_sql_text_is_data(self):
        for text in ("x'; drop table core.people; --", "%", "_", "' or 1=1 --", "\\"):
            self.assertEqual(search_subjects(self.service, text)["matches"], [])
        self.assertEqual(self.db.execute("select count(*) from core.people").fetchone()[0], 7)

    def test_missing_name_tables_is_unavailable_not_empty(self):
        self.db.execute("drop table core.people")
        result = search_subjects(self.service, "jones", kind="player")
        self.assertEqual(result["analysis"], "unavailable")
        self.assertEqual(result["reasons"], ["missing_dataset"])
        # Searching both kinds with one table missing is unavailable too, not a
        # quiet search of the teams alone.
        both = search_subjects(self.service, "angels")
        self.assertEqual(both["reasons"], ["missing_dataset"])
        self.assertEqual(self.ids("angels", kind="team"), ["ANA", "LAA"])

    def test_rejects_bad_arguments(self):
        for args in (("",), ("x" * 101,), (None,)):
            with self.assertRaises(ValueError):
                search_subjects(self.service, *args)
        with self.assertRaises(ValueError):
            search_subjects(self.service, "jones", kind="league")
        with self.assertRaises(ValueError):
            search_subjects(self.service, "jones", limit=0)

    def test_exact_lookup_unchanged(self):
        # resolve_subjects keeps exact matching for its existing callers.
        self.assertEqual(self.service.resolve_subjects("ohtani")[0]["id"], "ohtansh01")
        self.assertEqual(self.service.resolve_subjects("oht"), [])


class SearchEndpoint(TestCase):
    """The HTTP contract Marc's search box uses."""

    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="fan@example.com", email="fan@example.com", password="unused-pass-1"
        )
        self.client.force_login(self.user)
        self.db = fixture_db()
        self.addCleanup(self.db.close)
        patcher = patch.object(Service, "connection", fake_connection(self.db))
        patcher.start()
        self.addCleanup(patcher.stop)

    def get(self, **params):
        response = self.client.get("/api/search/", params)
        return response, json.loads(response.content)

    def test_login_required_with_json_not_a_redirect(self):
        self.client.logout()
        response, body = self.get(q="jones")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertEqual(body["status"], "unauthenticated")
        self.assertEqual(body["error"], "authentication_required")

    def test_player_match(self):
        response, body = self.get(q="ohtani")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["snapshot_id"], SNAPSHOT)
        self.assertFalse(body["ambiguous"])
        self.assertEqual(
            body["results"],
            [
                dict(
                    kind="player",
                    id="ohtansh01",
                    franchise_id=None,
                    name="Shohei Ohtani",
                    names=["Shohei Ohtani"],
                    first_year=2018,
                    last_year=2025,
                    match="exact",
                    shares_name=False,
                )
            ],
        )

    def test_team_match(self):
        response, body = self.get(q="red sox", type="team")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["type"], "team")
        self.assertEqual([(r["kind"], r["id"], r["name"]) for r in body["results"]],
                         [("team", "BOS", "Boston Red Sox")])

    def test_ambiguous_names_are_marked_not_picked(self):
        response, body = self.get(q="Chris Jones")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(body["ambiguous"])
        self.assertEqual([r["id"] for r in body["results"]], ["jonesch01", "jonesch02"])
        self.assertTrue(all(r["shares_name"] for r in body["results"]))
        self.assertEqual([r["first_year"] for r in body["results"]], [1990, 2000])

    def test_truncated_counts_as_ambiguous(self):
        response, body = self.get(q="jones", limit="1")
        self.assertEqual(len(body["results"]), 1)
        self.assertTrue(body["truncated"])
        self.assertTrue(body["ambiguous"])

    def test_empty_result_is_200_with_empty_list(self):
        response, body = self.get(q="zzzz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["results"], [])
        self.assertFalse(body["ambiguous"])

    def test_no_statistics_in_the_response(self):
        _, body = self.get(q="an")
        allowed = {"kind", "id", "franchise_id", "name", "names", "first_year", "last_year", "match", "shares_name"}
        for result in body["results"]:
            self.assertEqual(set(result), allowed)

    def test_bad_input_gives_400_with_a_plain_message(self):
        cases = (
            ({}, "q"),
            ({"q": "   "}, "q"),
            ({"q": " a "}, "q"),
            ({"q": "x" * 101}, "q"),
            ({"q": "jo\x00nes"}, "q"),
            ({"q": "jones", "type": "league"}, "type"),
            ({"q": "jones", "type": "Player"}, "type"),
            ({"q": "jones", "limit": "0"}, "limit"),
            ({"q": "jones", "limit": "26"}, "limit"),
            ({"q": "jones", "limit": "-1"}, "limit"),
            ({"q": "jones", "limit": "ten"}, "limit"),
            ({"q": "jones", "limit": "1.5"}, "limit"),
            ({"q": "jones", "sort": "name"}, "sort"),
        )
        for params, field in cases:
            with self.subTest(params=params):
                response, body = self.get(**params)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(body["status"], "invalid")
                self.assertEqual(body["field"], field)
                self.assertTrue(body["message"])
        response = self.client.get("/api/search/?q=jones&q=smith")
        self.assertEqual(response.status_code, 400)

    def test_boundary_lengths_and_limits_accepted(self):
        for params in ({"q": "ab"}, {"q": "x" * 100}, {"q": "jones", "limit": "1"},
                       {"q": "jones", "limit": "25"}, {"q": "jones", "type": ""}):
            with self.subTest(params=params):
                self.assertEqual(self.get(**params)[0].status_code, 200)

    def test_sql_like_input_is_harmless(self):
        for q in ("'; drop table core.people; --", "' or '1'='1", "%%", "__"):
            with self.subTest(q=q):
                response, body = self.get(q=q)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(body["results"], [])
        self.assertEqual(self.db.execute("select count(*) from core.people").fetchone()[0], 7)

    def test_post_without_csrf_token_is_django_403(self):
        # CSRF protection stays on: Django refuses the POST before the view runs.
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        response = client.post("/api/search/", {"q": "jones"})
        self.assertEqual(response.status_code, 403)

    def test_post_with_csrf_token_is_405_json(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        # A well-formed token in both the cookie and the header passes CSRF.
        token = "SearchCsrfToken0123456789abcdefg"
        client.cookies["csrftoken"] = token
        response = client.post("/api/search/", {"q": "jones"}, HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 405)
        self.assertEqual(response["Allow"], "GET")
        self.assertEqual(
            json.loads(response.content), {"status": "invalid", "message": "Use GET to search."}
        )

    def test_head_is_405(self):
        response = self.client.head("/api/search/", {"q": "jones"})
        self.assertEqual(response.status_code, 405)
        self.assertEqual(response["Allow"], "GET")

    def test_per_user_data_is_not_cached_and_session_untouched(self):
        response, _ = self.get(q="jones")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertIn("private", response["Cache-Control"])
        self.assertNotIn("sessionid", response.cookies)

    def test_service_stops_pass_their_delivery_through(self):
        for error, reason, delivery in (
            (TimeoutError(), "timed_out", "timed_out"),
            (duckdb.OutOfMemoryException("budget"), "memory_budget", "failed"),
        ):
            with self.subTest(reason=reason):
                with patch.object(Service, "connection", side_effect=error):
                    response, body = self.get(q="jones")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(body["status"], "unavailable")
                self.assertEqual(body["reasons"], [reason])
                self.assertEqual(body["delivery"], delivery)
                self.assertTrue(body["message"])
                self.assertNotIn("results", body)

    def test_missing_name_table_is_unavailable(self):
        self.db.execute("drop table core.people")
        for params in ({"q": "jones", "type": "player"}, {"q": "angels"}):
            with self.subTest(params=params):
                response, body = self.get(**params)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(body["status"], "unavailable")
                self.assertEqual(body["reasons"], ["missing_dataset"])
                self.assertEqual(body["delivery"], "completed")
                self.assertNotIn("results", body)
        response, body = self.get(q="angels", type="team")
        self.assertEqual(body["status"], "ok")

    def test_read_errors_are_query_failed_not_a_500(self):
        for error in (
            sqlite3.OperationalError("database is locked"),
            OSError("disk"),
            duckdb.IOException("cannot open"),
        ):
            with self.subTest(error=type(error).__name__):
                with (
                    patch.object(Service, "connection", side_effect=error),
                    self.assertLogs("search.views", "ERROR"),
                ):
                    response, body = self.get(q="jones")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response["Content-Type"], "application/json")
                self.assertEqual(body["status"], "unavailable")
                self.assertEqual(body["reasons"], ["query_failed"])
                self.assertEqual(body["delivery"], "failed")
                self.assertNotIn("database is locked", body["message"])


class SearchWithoutSnapshot(TestCase):
    """No published snapshot on the machine: unavailable, never zero rows."""

    def test_no_snapshot_is_unavailable(self):
        user = get_user_model().objects.create_user(
            username="fan@example.com", email="fan@example.com", password="unused-pass-1"
        )
        self.client.force_login(user)
        with tempfile.TemporaryDirectory() as folder, patch("search.views.ROOT", Path(folder)):
            response = self.client.get("/api/search/", {"q": "jones"})
        body = json.loads(response.content)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["status"], "unavailable")
        self.assertEqual(body["analysis"], "unavailable")
        self.assertEqual(body["reasons"], ["snapshot_unavailable"])
        self.assertIn("no statistics snapshot", body["message"])
        self.assertNotIn("results", body)

    def test_unreadable_catalog_is_query_failed(self):
        # The real catalog code, given a folder where catalog.sqlite3 cannot be opened.
        user = get_user_model().objects.create_user(
            username="fan@example.com", email="fan@example.com", password="unused-pass-1"
        )
        self.client.force_login(user)
        with tempfile.TemporaryDirectory() as folder, patch("search.views.ROOT", Path(folder)):
            (Path(folder) / "catalog.sqlite3").mkdir()
            with self.assertLogs("search.views", "ERROR"):
                response = self.client.get("/api/search/", {"q": "jones"})
        body = json.loads(response.content)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["reasons"], ["query_failed"])
