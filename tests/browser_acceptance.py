"""Opt-in browser acceptance tests for Chrome and Firefox.

Run with `uv run --locked --group browser-tests python manage.py test tests.browser_acceptance`.
The Django test runner enforces in-memory SQLite; search uses an in-memory DuckDB
built from the checked-in 2025 Harrison Bader sample fixture.
"""

import csv
import os
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import duckdb
from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from ingestion.queries.service import Service
from tests.django_db import setUpModule, tearDownModule  # noqa: F401

PASSWORD = "curveball-ledger-4412"
SNAPSHOT_ID = "b" * 32


@contextmanager
def fixture_connection(_service, version=None):
    yield SNAPSHOT_ID, _service._browser_test_database


class BrowserAcceptance(StaticLiveServerTestCase):
    """Exercise the rendered pages and their real Django endpoints in two browsers."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._old_async_unsafe = os.environ.get("DJANGO_ALLOW_ASYNC_UNSAFE")
        # Playwright's sync adapter runs an event loop on this thread. These
        # tests use Django's synchronous ORM against guarded in-memory SQLite.
        os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"
        cls.playwright = sync_playwright().start()
        cls.browsers = {}
        try:
            for name in ("chromium", "firefox"):
                cls.browsers[name.title()] = getattr(cls.playwright, name).launch()
        except PlaywrightError as error:
            for browser in cls.browsers.values():
                browser.close()
            cls.playwright.stop()
            cls._restore_async_unsafe()
            super().tearDownClass()
            raise RuntimeError(
                "Playwright could not launch a browser. On Linux or WSL, install its "
                "system dependencies with `sudo .venv/bin/playwright install-deps chromium firefox`."
            ) from error

    @classmethod
    def tearDownClass(cls):
        for browser in cls.browsers.values():
            browser.close()
        cls.playwright.stop()
        cls._restore_async_unsafe()
        super().tearDownClass()

    @classmethod
    def _restore_async_unsafe(cls):
        if cls._old_async_unsafe is None:
            os.environ.pop("DJANGO_ALLOW_ASYNC_UNSAFE", None)
        else:
            os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = cls._old_async_unsafe

    def setUp(self):
        self.database = duckdb.connect(":memory:")
        self._seed_demo_player()
        Service._browser_test_database = self.database
        self.connection_patch = patch.object(Service, "connection", fixture_connection)
        self.connection_patch.start()

    def tearDown(self):
        self.connection_patch.stop()
        del Service._browser_test_database
        self.database.close()

    def _seed_demo_player(self):
        fixture = Path(__file__).parent / "fixtures" / "lahman-bader-2025.csv"
        with fixture.open(newline="", encoding="utf-8") as source:
            player_id = next(csv.DictReader(source))["playerID"]
        self.demo_player_id = player_id
        self.database.execute("create schema core")
        self.database.execute(
            "create table core.people(playerID varchar, nameFirst varchar, "
            "nameLast varchar, nameGiven varchar, debut varchar, finalGame varchar)"
        )
        # The fixture README identifies this source-backed player as Harrison Bader.
        self.database.execute(
            "insert into core.people values (?, 'Harrison', 'Bader', 'Harrison', null, null)",
            [player_id],
        )
        self.database.execute(
            "create table core.team_seasons(yearID integer, teamID varchar, "
            "franchID varchar, name varchar)"
        )

    def _each_browser(self, action):
        for name, browser in self.browsers.items():
            with self.subTest(browser=name):
                context = browser.new_context()
                try:
                    page = context.new_page()
                    action(page, name)
                finally:
                    context.close()

    def _make_user(self, suffix):
        email = f"{suffix.lower()}@example.test"
        get_user_model().objects.create_user(
            username=email, email=email, password=PASSWORD
        )
        return email

    def _login(self, page, email):
        page.goto(f"{self.live_server_url}/login/")
        page.get_by_label("Email").fill(email)
        page.get_by_label("Password").fill(PASSWORD)
        page.get_by_role("button", name="Log In").click()
        page.get_by_role("heading", name="Your baseball workspace").wait_for()

    def test_signup_success(self):
        def run(page, browser_name):
            email = self._email_for(browser_name)
            page.goto(f"{self.live_server_url}/signup/")
            page.get_by_label("Email").fill(email)
            page.get_by_label("Password", exact=True).fill(PASSWORD)
            page.get_by_label("Confirm password").fill(PASSWORD)
            page.get_by_role("button", name="Create Account").click()
            page.get_by_role("heading", name="Your baseball workspace").wait_for()
            self.assertEqual(get_user_model().objects.filter(email=email).count(), 1)

        self._each_browser(run)

    def test_signup_common_failure_shows_password_mismatch(self):
        def run(page, _browser_name):
            page.goto(f"{self.live_server_url}/signup/")
            page.get_by_label("Email").fill("fan@example.test")
            page.get_by_label("Password", exact=True).fill(PASSWORD)
            page.get_by_label("Confirm password").fill(PASSWORD + "x")
            page.get_by_role("button", name="Create Account").click()
            page.get_by_text("The passwords do not match.").wait_for()
            self.assertEqual(get_user_model().objects.count(), 0)

        self._each_browser(run)

    def test_login_success(self):
        def run(page, browser_name):
            self._login(page, self._make_user(browser_name))
            self.assertIn("/dashboard/", page.url)

        self._each_browser(run)

    def test_login_common_failure_shows_generic_message(self):
        def run(page, _browser_name):
            page.goto(f"{self.live_server_url}/login/")
            page.get_by_label("Email").fill("missing@example.test")
            page.get_by_label("Password", exact=True).fill(PASSWORD)
            page.get_by_role("button", name="Log In").click()
            page.get_by_role("alert").get_by_text(
                "The email or password is incorrect."
            ).wait_for()

        self._each_browser(run)

    def test_search_returns_verified_demo_sample_player(self):
        def run(page, browser_name):
            self._login(page, self._make_user(browser_name))
            page.goto(f"{self.live_server_url}/statistics/")
            page.get_by_label("Search players or teams").fill("Bader")
            result = page.get_by_role("button", name="Harrison Bader")
            result.wait_for()
            result.click()
            page.get_by_text("Selected player: Harrison Bader").wait_for()
            self.assertEqual(
                page.locator("#selected-subject").get_attribute("data-selected-id"),
                self.demo_player_id,
            )

        self._each_browser(run)

    def test_search_empty_state(self):
        def run(page, browser_name):
            self._login(page, self._make_user(browser_name))
            page.goto(f"{self.live_server_url}/statistics/")
            page.get_by_label("Search players or teams").fill("NotAPlayer")
            page.get_by_text('No players or teams match "NotAPlayer".').wait_for()

        self._each_browser(run)

    def test_search_error_state(self):
        def run(page, browser_name):
            self._login(page, self._make_user(browser_name))
            failure = duckdb.IOException("fixture read failed")
            # The view logs the read failure with its traceback; capture it so
            # the expected error is checked instead of printed.
            with patch.object(Service, "connection", side_effect=failure), \
                    self.assertLogs("search.views", "ERROR") as logs:
                page.goto(f"{self.live_server_url}/statistics/")
                page.get_by_label("Search players or teams").fill("Bader")
                page.get_by_text(
                    "Search could not read the statistics data. Try again."
                ).wait_for()
            self.assertIn("search could not read the snapshot or catalog", logs.output[0])

        self._each_browser(run)

    def test_glossary_lists_terms_and_finds_abbreviation(self):
        def run(page, browser_name):
            self._login(page, self._make_user(browser_name))
            page.get_by_role("link", name="Help").click()
            page.get_by_role("heading", name="Baseball glossary").wait_for()
            page.get_by_text("Batting average").wait_for()
            page.get_by_text("Earned run average").wait_for()
            page.get_by_label("Search by abbreviation").fill("obp")
            page.get_by_role("button", name="Search").click()
            page.get_by_text("On-base percentage").wait_for()
            self.assertEqual(page.locator(".glossary-term").count(), 1)
            self.assertFalse(page.get_by_text("Batting average").count())

        self._each_browser(run)

    def test_glossary_unknown_abbreviation_has_an_empty_state(self):
        def run(page, browser_name):
            self._login(page, self._make_user(browser_name))
            page.goto(f"{self.live_server_url}/help/?q=XYZ")
            page.get_by_role("status").get_by_text(
                "No glossary term matches “XYZ”."
            ).wait_for()

        self._each_browser(run)

    @staticmethod
    def _email_for(browser_name):
        return f"{browser_name.lower()}@example.test"
