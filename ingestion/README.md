# Using the ingestion package

`ingestion` downloads baseball data, builds a versioned DuckDB database, and serves statistics with the source evidence behind each result. You can use it from the command line or import the same service into Python. Both work locally without Django or PostgreSQL credentials.

## Find the code

| If you are working on… | Start here |
| --- | --- |
| Downloading files, replaying a manifest, or resuming historical downloads | [acquisition/](acquisition/) |
| Turning source rows into typed tables, building DuckDB snapshots, or publishing an update | [database/](database/). The table definitions are in [schema.sql](database/schema.sql) and the derived relations are in [views.sql](database/views.sql). |
| Answering baseball questions, defining metrics, or exposing them through Django | [queries/](queries/). The Python entry point is [Service](queries/service.py), and the Django routes call [http.py](queries/http.py). |
| Checking accuracy, producing coverage reports, or measuring performance | [reports/](reports/) |

Run `python -m ingestion --help` for the main CLI. Import `Service` from `ingestion.queries.service` and run download commands with `python -m ingestion.acquisition.sources`.

## Open the database

Run these commands in Bash from the **repository root**, the directory containing `pyproject.toml`. The project uses Python 3.12 and uv. The `ingest` dependency group includes `pybaseballstats==0.6.5` for Baseball Savant downloads.

```bash
uv sync --locked --group ingest
uv run --locked python -m ingestion doctor
```

`doctor` prints the data directory and an `active` pair containing the publication generation and snapshot ID. If the ID is present, skip ahead to **Query the published snapshot**. Teammates with a shared DuckDB file can activate it with the ID and checksum supplied by its owner.

```bash
uv run --locked python -m ingestion adopt SNAPSHOT_ID --sha256 SHA256 --file PATH_TO_DUCKDB
uv run --locked python -m ingestion validate
```

Adoption verifies the file, checks its embedded ID, and makes it available to both the CLI and Django. For a source build, follow the demonstration below. Both entry points read `INGESTION_DATA` from the shell or repository-root `.env` and resolve relative paths against the repository root. The default is `data/local/analytics/`.

## Build the demonstration database

The checked-in manifest lists the exact source files for the examples. Replay reuses local files with matching checksums and downloads missing files automatically. For offline use, retain the manifest and its matching `raw/` files.

```bash
manifest=documentation/ingestion/manifests/inputs.json
uv run --locked --group ingest python -m ingestion.acquisition.replay "$manifest"
candidate=$(uv run --locked python -m ingestion build --manifest "$manifest" | tr -d '"')
uv run --locked python -m ingestion publish "$candidate"
uv run --locked python -m ingestion validate
```

`build` creates a private snapshot. `publish` makes it active for subsequent queries. `validate` checks the published file's checksum and prints its recorded data checks.

## Query the published snapshot

```bash
uv run --locked python -m ingestion query documentation/ingestion/examples/dodgers.json
uv run --locked python -m ingestion research documentation/ingestion/examples/walks.json
```

The first request calculates Dodgers slugging against left-handed pitching over the last 20 completed regular-season games at the September 30, 2025 cutoff and compares it with the rest of the NL over the same dates. The demonstration produces **94 total bases in 207 at-bats** for the Dodgers. The league cell is incomplete at this cutoff because some opponents’ final statuses were first verified later. The second request counts runs after a leadoff walk for the team and game specified in the file.

Read each metric cell's `status` with its `value`. A `valid` cell contains a verified value. An `incomplete` cell has a null headline value. A `partial` analysis can contain both. For example, the service can verify Boston's own record while withholding an NL comparison if teams are missing from that league. The `reasons` list identifies the gap. Unresolved totals are null. An observed subtotal has its own label. The result and saved evidence identify the snapshot as historical, synthetic or mixed and list any fixture batches.

`sample.state` describes which games or stints belong in the answer. A known-empty player window yields zero at-bats. A known game can lack pitch tracking and still support research using its play-by-play. For a local batting excerpt, set `coverage_policy` to `observed` to see the pooled value for the stints present in the file. A league leaderboard requires evidence for the entire league. [Example requests](../documentation/ingestion/examples/)

## Use the service from Python

Start Python with `uv run --locked python` from the repository root. This example changes the opposing pitcher's hand while keeping the original snapshot and 20 games. It then retrieves the games that contributed to the follow-up.

```python
import json
from pathlib import Path

from ingestion.queries.service import Service

service = Service()
request = json.loads(Path("documentation/ingestion/examples/dodgers.json").read_text())
left = service.query_stats(request)
right = service.query_stats({
    **request,
    "sample_ref": left["sample"]["sample_ref"],
    "event_filters": {"pitcher_hand": "R"},
})
print(right["analysis"], right["rows"][0]["cells"]["slg"])

evidence = service.get_analysis_evidence(right["analysis_id"], limit=20)
print([game["gid"] for game in evidence["membership"]])
```

Use `service.analyze_events(request)` for the research templates. The `analysis_id` in a result also works with the CLI's `evidence` command in the same standalone data directory.

## Acquire new data

| Task | Command from the repository root |
| --- | --- |
| Fetch a single day of Savant pitch data | `uv run --locked --group ingest python -m ingestion.acquisition.sources --day 2025-09-28` |
| Fetch a Retrosheet season, its MLB schedule, and Lahman tables | `uv run --locked --group ingest python -m ingestion.acquisition.sources --retro 2025 --schedule 2025 --lahman` |
| Inspect download receipts and failures | `uv run --locked python -m ingestion sources` |
| Start or resume historical Savant acquisition | `uv run --locked --group ingest python -m ingestion.acquisition.history --start 2008 --end 2024` |

Downloads land in `raw/` under the data directory. The historical worker records progress by season in `history/` and reuses completed days when restarted. Newly downloaded data becomes queryable after you build and publish a snapshot that includes it. For expanding an existing database, use the refresh procedure that matches the changed source. [Operations runbook](../documentation/ingestion/runbook.md) · [Published coverage](../documentation/ingestion/coverage.md) · [Database schema](../documentation/ingestion/schema.md) · [Table and column dictionary](../documentation/ingestion/data-dictionary.md)
