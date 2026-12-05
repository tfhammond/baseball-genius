"""The guards that keep every test run off the team's shared PostgreSQL database."""

import os
import sys
import unittest
import warnings
from unittest.mock import patch

import tests.django_db as django_db

from django.test import override_settings
from django.test.runner import DiscoverRunner

import manage

POSTGRES = {"default": {"ENGINE": "django.db.backends.postgresql", "NAME": "shared"}}


class Guards(unittest.TestCase):
    def test_runner_refuses_postgres_before_django_builds_anything(self):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # override_settings warns about DATABASES
            with (
                patch.object(DiscoverRunner, "setup_databases", side_effect=AssertionError("reached")),
                override_settings(DATABASES=POSTGRES),
                self.assertRaisesRegex(RuntimeError, "Refusing to create test tables"),
            ):
                django_db.InMemorySQLiteRunner().setup_databases()

    def test_module_setup_refuses_postgres(self):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with (
                override_settings(DATABASES=POSTGRES),
                self.assertRaisesRegex(RuntimeError, "Refusing to create test tables"),
            ):
                django_db.setUpModule()

    def test_manage_test_always_uses_test_settings_unless_given_settings(self):
        cases = (
            (["manage.py", "test"], "tests.settings"),
            (["manage.py", "test", "tests.test_accounts"], "tests.settings"),
            (["manage.py", "test", "--settings=other"], "config.settings"),
            (["manage.py", "check"], "config.settings"),
        )
        for argv, expected in cases:
            seen = {}
            with (
                patch.dict(os.environ, {"DJANGO_SETTINGS_MODULE": "config.settings"}),
                patch.object(sys, "argv", argv),
                patch(
                    "django.core.management.execute_from_command_line",
                    lambda _argv: seen.setdefault("module", os.environ["DJANGO_SETTINGS_MODULE"]),
                ),
            ):
                manage.main()
            self.assertEqual(seen["module"], expected, argv)

    def test_module_setup_restores_the_in_memory_name_so_a_second_module_works(self):
        from django.conf import settings

        if settings.DATABASES["default"]["NAME"] != ":memory:":
            self.skipTest("manage.py test owns the test database in this run")
        for _ in range(2):
            django_db.setUpModule()
            try:
                self.assertIn("testserver", settings.ALLOWED_HOSTS)
                self.assertNotEqual(settings.DATABASES["default"]["NAME"], ":memory:")
            finally:
                django_db.tearDownModule()
            self.assertEqual(settings.DATABASES["default"]["NAME"], ":memory:")
