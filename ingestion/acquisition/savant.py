"""Use the project's pinned pybaseballstats downloader, keeping its streamed CSV bytes."""

import asyncio
import os
import tempfile
from importlib.metadata import version
from pathlib import Path


def daily_url(day):
    # Keep the historical receipt's URL and row order for checksum replay.
    return (
        "https://baseballsavant.mlb.com/statcast_search/csv?all=true&type=details"
        f"&player_type=pitcher&game_date_gt={day}&game_date_lt={day}"
    )


def download_csv(url, destination):
    # pitch_by_pitch_data returns Polars frames. Its download layer additionally exposes
    # the spool directory, allowing us to retain the exact response before normalization.
    try:
        from pybaseballstats._utils.statcast_utils import _fetch_all_data
    except ImportError as exc:
        raise RuntimeError("Savant acquisition requires uv run --group ingest") from exc
    with tempfile.TemporaryDirectory(dir=destination.parent) as folder:
        chunks = asyncio.run(
            _fetch_all_data(
                [url], 1, concurrency=1, show_progress=False, output_dir=Path(folder)
            )
        )
        if len(chunks) != 1 or not isinstance(chunks[0], Path):
            raise RuntimeError("pybaseballstats returned no source CSV for this date")
        os.replace(chunks[0], destination)
    return version("pybaseballstats")
