# Operating the statistical database

Use the repository's locked Python 3.12 environment. The examples use the repository root as the working directory. On Windows use WSL for the Bash examples. Set `INGESTION_DATA` to move raw extracts, receipts, normalization checkpoints, the SQLite publication catalog, DuckDB snapshots and standalone evidence together. Django and the CLI read the same repository-root `.env`, with a shell setting taking precedence. A relative path starts at the repository root. The default is the Git-ignored `data/local/analytics`. SQLite holds the local publication pointer and generation. Django application records use the existing PostgreSQL configuration.

## Activate a shared file

Get the owner's DuckDB file, snapshot ID and SHA-256. This verifies the bytes and embedded ID before making the snapshot active in the local catalog.

```bash
uv run --locked python -m ingestion adopt SNAPSHOT_ID --sha256 SHA256 --file PATH_TO_DUCKDB
uv run --locked python -m ingestion validate
```

If the file is already in `$INGESTION_DATA/snapshots/SNAPSHOT_ID.duckdb`, omit `--file`. The owner can get the ID and digest from `ingestion validate`. [Current release](status.md)

## Acquire and build

```bash
uv sync --locked --group ingest
uv run --locked python -m ingestion doctor
uv run --locked --group ingest python -m ingestion.acquisition.sources --retro 1910 2025 --events 1910 2025 --lahman --schedule 2025 --live 778563
uv run --locked --group ingest python -m ingestion.acquisition.sources --day 2025-09-22 --through 2025-09-28
uv run --locked python -m ingestion.acquisition.finality 2025-09-01 2025-09-30 --as-of 2025-09-30
uv run --locked --group ingest python -m ingestion.acquisition.sources --all-retro
uv run --locked python -m ingestion.database.backfill
uv run --locked python -m ingestion sources
```

Acquisition records the URL, retrieval time, batch key, parser version, size and checksum. A pinned copy of the release is identified by its content digest. Local rebuilds can use an existing `raw/` tree and an input manifest offline. Keep the manifest and raw files together for long-term replay. If an upstream corrects a file, replay detects a changed digest. The old bytes must then come from your retained copy. Historical failure receipts record earlier attempts even after a successful retry. The finality command with `--as-of` asks for MLB’s archived state at the end of that UTC date. If an archived response still shows play in progress, the command lists the affected game and preserves the accepted receipt. A later final observation supports later cutoffs.

```bash
uv run --locked --group ingest python -m ingestion.acquisition.replay documentation/ingestion/manifests/inputs.json
candidate=$(uv run --locked python -m ingestion build --manifest documentation/ingestion/manifests/inputs.json | tr -d '"')
uv run --locked python -m ingestion publish "$candidate"
uv run --locked python -m ingestion validate
uv run --locked python -m ingestion coverage
uv run --locked python -m ingestion resolve 'Los Angeles Dodgers'
uv run --locked python -m ingestion query documentation/ingestion/examples/stints.json
uv run --locked python -m ingestion query documentation/ingestion/examples/leaders.json
uv run --locked python -m ingestion query documentation/ingestion/examples/tracking.json
```

A build uses one receipt per source scope. To select currently downloaded inputs, use `build --retro 1910 2025 --save-manifest data/local/selected.json`. This includes all downloaded Lahman tables, Savant days, final plays and schedules. Add any acquired Retrosheet seasons to the year list. Published files are self-contained and read-only. Each reusable partition records its file checksums and a fingerprint of the parser, schema and DuckDB version. Replay restores pinned bytes and preserves any newer accepted receipt.

## Refresh and rollback

```bash
prior=$(uv run --locked python -c 'from ingestion.database.snapshots import active; print(active()[1])')
uv run --locked --group ingest python -m ingestion.acquisition.sources --refresh --retro 2025
candidate=$(uv run --locked python -m ingestion build --retro 1910 2025 | tr -d '"')
uv run --locked python -m ingestion publish "$candidate"
uv run --locked python -m ingestion rollback "$prior"
```

Choose the full intended season list on every refresh. Rebuilding from replacement batches removes obsolete children. Publishing verifies the closed artifact checksum and checks the generation under a SQLite write transaction. A stale candidate requires a fresh build. Published versions remain on disk until explicitly retired. The retire command refuses the active and previous versions and any leased version. Queue consumers can hold a lease using the pin context manager before dispatch. Saved evidence persists independently. Disk use grows with retained versions.

## Use the service

```python
import json
from pathlib import Path
from ingestion.queries.service import Service

service = Service()
request = json.loads(Path("documentation/ingestion/examples/dodgers.json").read_text())
left = service.query_stats(request)
right = service.query_stats({
    **request,
    "event_filters": {"pitcher_hand": "R"},
    "sample_ref": left["sample"]["sample_ref"],
})
evidence = service.get_analysis_evidence(right["analysis_id"], offset=0, limit=20)
```

A completed-game request orders by official date and doubleheader number and tests final status at the end of the UTC day. Evidence includes the last play, the date by which MLB was observed to report final, and any Retrosheet resumption date. Timecoded MLB feeds establish a historical upper bound. A current final feed establishes that bound at retrieval. An unknown completion at the selected boundary withholds the result. A date-range query selects by official date and uses the pinned corrected release. It can include a suspended game whose final line became available later. The season method pools native complete-season records. The `AL+NL` scope explicitly combines those leagues. Use the released league ID for another competition.

Game-location filters accept `home` and `away`. Use `game_filters` to select the last N qualifying games and `within_window_game_filters` to filter the resolved N. The pitcher-hand method attributes team outcomes to the actual opposing pitcher's hand. The leadoff-walk template excludes scoring on the anchor play, includes later non-PA actions and counts zero-run qualifying halves. Pitch templates use same-provider PA keys. Automatic count actions have separate treatment. Release speed uses known source values in the supported 2025 sample. Tracking requests select one season and disclose adjusted PitchFX or Statcast out-of-hand release speed.

Use Django's normal session and CSRF handling to POST JSON to `/api/stats/query_stats/`, `analyze_events/`, `get_analysis_evidence/`, `get_live_game/`, `resolve_subjects/` or `describe_capabilities/`. The URL prefix applies to each operation. Authenticated requests save evidence under the user's own directory. Standalone work uses a separate evidence root. UI and model callers should display the returned values, components, cell status and provenance. Direct Python validation raises ValueError. HTTP maps malformed requests to status 400.

## Verify

```bash
uv run --locked python -m unittest
uv run --locked python manage.py check
uv run --locked --group ingest python -m ingestion.acquisition.replay documentation/ingestion/manifests/auxiliary-inputs.json
uv run --locked python -m ingestion.reports.verify
uv run --locked python -m ingestion.reports.benchmark
```

Run the release verifier with the historical manifest and the auxiliary MLB receipts installed. It checks the September 2025 example at its original cutoff and again at a later verified cutoff. It also compares both archived final scores with Retrosheet. The benchmark warms four requests and runs the same mix with one and twenty concurrent clients. Running either command replaces its local report.

To publish all accepted historical seasons, run the following after normalization. Check the resulting year list in the manifest before promotion.

```bash
uv run --locked python -m ingestion.database.backfill
candidate=$(uv run --locked python -m ingestion build --all-normalized --save-manifest data/local/all-normalized.json | tr -d '"')
uv run --locked python -m ingestion publish "$candidate"
uv run --locked python -m ingestion validate
```

To acquire the covered 2025 tracking season, use `uv run --locked --group ingest python -m ingestion.acquisition.sources --tracking-season 2025`. To acquire a single historical overlap and a live schedule check, use `uv run --locked --group ingest python -m ingestion.acquisition.sources --day 2016-09-25 --schedule 2016 --schedule-day 2026-12-01`. The adapter accepts other bounded dates through `--day` and `--through`. Review the game's mapped competition and outcome/trace coverage before claiming support at a new grain or era.

`python -m ingestion.database.tracking_refresh --save-manifest data/local/expanded.json` combines the active release's historical receipts with the selected tracking and schedule receipts, then runs the standard snapshot build and validation. An explicit `--inputs` list must include every tracking day and schedule you want in the new release. Keep the historical source files or verified partitions available. Allow time for a full build. Its stdout is the candidate ID for `publish`. Recreate the coverage reports with `python -m ingestion.reports.coverage`.

The additional Django route `/api/stats/get_current_schedule/` accepts a `day` in ISO format. It returns scheduled, postponed, in-progress and final states as supplied in the archived response. Use `sources --refresh --schedule-day YYYY-MM-DD` or `--refresh --live GAME_ID` to update the cache. An in-progress game is fresh only when both the provider timestamp and retrieval are within 120 seconds. Local imports are archival and return stale immediately. A failed validation keeps the last accepted receipt.

For queued work wrap submission and execution in `with ingestion.database.snapshots.pin(root, snapshot_id) as pinned:` and pass `pinned` to the worker. A crash leaves a conservative lease. Inspect the local catalog before administratively recovering abandoned leases. The standalone `retire` command takes a previously published snapshot ID and checks active, previous and outstanding references before removing its file.

## Resumable earlier tracking seasons

```bash
uv run --locked --group ingest python -m ingestion.acquisition.history --start 2008 --end 2024
```

This long-running operation works backward by season. Each season uses the completed regular-season dates in the MLB schedule and saves downloaded bytes plus typed daily partitions. Each `history/<year>.json` file lists requested dates, accepted dates and failures. Rerun the same command after interruption. Completed days reuse their content-addressed files. New periods still need snapshot publication, game mapping and outcome reconciliation before they are queryable. Inspect `tracking.outcome_coverage` and `tracking.trace_coverage` in the candidate. Use `tracking_refresh --inputs` with an explicit list of schedule and Savant receipts to choose the next verified release.

For a local file, `python -m ingestion.acquisition.local tests/fixtures/lahman-bader-2025.csv --key lahman-Batting --release 2025-excerpt --source Rdatasets-Lahman-Batting` registers its original bytes, checksum and local-file provenance. Use a separate `INGESTION_DATA` directory for excerpts and synthetic tests. Local scope, downloaded scope and release-wide reconciliation are different evidence levels.

Ordinary batting and pitching requests can set `coverage_policy` to `observed` to inspect an incomplete cell's observed subset. The separate `observed` object gives its contributing rows, pooled components and denominators. The headline value stays withheld for incomplete coverage. An unresolved last-N boundary cannot supply a verified comparison sample.

The game selector checks Retrosheet totals against the requested team's season record. A league comparison requires coverage for every team in its own league. Player windows also check identity and, when games took place, roster appearance counts. A zero-PA lineup appearance counts as batting. A pitching-only box-score line does not establish a batting appearance.

An `UN`, blank or missing Savant pitch type leaves a pitch filter unresolved when it could change membership. Another classified pitch in the same plate appearance can still prove a `contains_pitch` match. Pitch queries admit up to 50,000 candidate actions across the request, including comparisons. A row over the available budget reports `tracking_action_limit` and a null value. Use a shorter date window for a pitch-level answer. Event research can reuse up to 500 verified team-games. Documented automatic terminal actions are known nonmatches for `ends_with_pitch`. Rerun queries saved before compiler version 3 to obtain a game reference checked under these coverage rules.

Location filters use the designated home or away side for both the anchor and the league comparison. An exceptional Retrosheet home-bats-first game needs schedule corroboration for the split.

## Provider adapters

Baseball Savant acquisition uses the Statcast download layer in the locked pybaseballstats 0.6.5 release. Its public pitch_by_pitch_data function returns a Polars frame. BatLab calls the same package downloader with an output directory so the original response survives before parsing. The version-specific call is isolated in ingestion/acquisition/savant.py. On upgrade, repeat the live-day checksum check in [the adapter report](reports/savant-adapter-check.json). The initial 2025 extracts were fetched directly. The package download reproduced the same bytes for the overlap day.

Use `uv run --locked --group ingest python -m ingestion.acquisition.sources --register` to retrieve the Chadwick crosswalk. Its 16 shards are pinned to one Git revision. MLBAM IDs join to canonical players only when explicit Retro IDs agree, available BBRef IDs are consistent and the mapping is unique. [Chadwick Persons Register](https://github.com/chadwickbureau/register) · [Open Data Commons Attribution License](https://opendatacommons.org/licenses/by/1-0/).

For the full published release, use the [historical manifest](manifests/historical-inputs.json) in place of the [demo manifest](manifests/inputs.json) in both replay and build. The smaller manifest reproduces the demonstrated requests more quickly. For the operational replay and the tracking measurement checks run the following commands after building the full release.

```bash
uv run --locked python -m ingestion.reports.verify_replay
uv run --locked python -m ingestion.reports.verify_tracking 2016-09-25
uv run --locked python -m ingestion.reports.verify_tracking 2025-09-28
```
