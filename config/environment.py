"""Project paths shared by standalone commands and Django."""

from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent
env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")
INGESTION_DATA = (
    BASE_DIR
    / Path(
        env("INGESTION_DATA", default="")
        # Support existing data paths configured before the rename.
        or env("SMALLBALL_DATA", default="")
        or "data/local/analytics"
    ).expanduser()
)
