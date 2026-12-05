#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys


def uses_explicit_settings(argv):
    return any(arg == "--settings" or arg.startswith("--settings=") for arg in argv)


def main():
    """Run administrative tasks."""
    if len(sys.argv) > 1 and sys.argv[1] == "test" and not uses_explicit_settings(sys.argv):
        # Tests run on in-memory SQLite. Django's runner would otherwise create a
        # test database on the team's shared PostgreSQL server, so this
        # overrides any DJANGO_SETTINGS_MODULE already in the environment.
        os.environ['DJANGO_SETTINGS_MODULE'] = 'tests.settings'
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
