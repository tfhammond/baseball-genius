# BatLab

BatLab uses Django and PostgreSQL for application records and versioned DuckDB files for baseball statistics. The statistical service runs locally without application credentials. For setup, data downloads, and Python usage, see the [ingestion package guide](ingestion/README.md).

## Run a verified analysis

If the data owner has given you a DuckDB file, activate it using the supplied ID and SHA-256. Both the CLI and Django will use it. [Snapshot setup](documentation/ingestion/runbook.md#activate-a-shared-file)

```bash
uv run --locked python -m ingestion adopt SNAPSHOT_ID --sha256 SHA256 --file PATH_TO_DUCKDB
```

From the repository root on macOS or Linux/WSL, run the following commands in Bash. The first sync installs the versions in the existing uv lockfile. Replay fetches the exact content referenced by the demonstration manifest and checks its SHA-256 before building.

```bash
uv sync --locked --group ingest
uv run --locked --group ingest python -m ingestion.acquisition.replay documentation/ingestion/manifests/inputs.json
candidate=$(uv run --locked python -m ingestion build --manifest documentation/ingestion/manifests/inputs.json | tr -d '"')
uv run --locked python -m ingestion publish "$candidate"
uv run --locked python -m ingestion query documentation/ingestion/examples/dodgers.json
uv run --locked python -m ingestion research documentation/ingestion/examples/contains.json
uv run --locked python -m ingestion research documentation/ingestion/examples/walks.json
```

The [operations guide](documentation/ingestion/runbook.md) covers acquisition, local inputs, refresh, evidence and rollback. The [coverage report](documentation/ingestion/coverage.md), [verification results](documentation/ingestion/reports/verification.json) and [implementation log](documentation/ingestion/status.md) identify the demonstrated scope and remaining work. The [schema dictionary](documentation/ingestion/schema.md) describes the database grains and joins.

**Retrosheet attribution**

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.
