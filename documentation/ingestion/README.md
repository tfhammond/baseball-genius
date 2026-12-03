# Ingestion package documentation

Start with [coverage.md](coverage.md) to see which seasons, games, and pitch records you can query. The database file itself lives under `data/local/analytics/snapshots/`. The [ingestion package](../../ingestion/README.md) builds and queries it. This folder holds the guides, inputs, examples, and reports that go with it.

| Folder | What the files do |
| --- | --- |
| [examples/](examples/) | Run these questions against the database. Start with the Dodgers example below. |
| [manifests/](manifests/) | Tell the builder which source files to load. |
| [reports/](reports/) | Show the results of verification and performance checks. |

## What do you want to know?

| Question | Open |
| --- | --- |
| Which seasons and sources are available? | [coverage.md](coverage.md) |
| How do players, teams, games, and pitches connect? | [schema.md](schema.md) |
| What does one row or a particular column mean? | [data-dictionary.md](data-dictionary.md) |
| How do I build, update, verify, or roll back the database? | [runbook.md](runbook.md) |
| What was implemented and what was still pending at handoff? | [status.md](status.md) |

## Examples you can run

Each file in `examples/` expresses one baseball question. For example, [dodgers.json](examples/dodgers.json) asks for Dodgers slugging against left-handed pitching over their last 20 completed regular-season games at the specified cutoff. Run it from the repository root against a published database.

```bash
uv run --locked python -m ingestion query documentation/ingestion/examples/dodgers.json
```

| Command | Other example questions |
| --- | --- |
| `ingestion query` | [1871 team totals](examples/historical.json), [2025 NL slugging leaders](examples/leaders.json), [Harrison Bader's totals across teams](examples/stints.json), [slider velocity and whiff rate](examples/tracking.json) |
| `ingestion research` | [Slugging in plate appearances containing a slider](examples/contains.json), [runs scored after a leadoff walk](examples/walks.json) |

## Files used to build the database

A **manifest** lists source files, where to fetch them, and their checksums. The ingestion package reads a manifest to reproduce a particular set of inputs.

| Manifest | When to use it |
| --- | --- |
| [inputs.json](manifests/inputs.json) | Build the smaller database used in the quick start. |
| [historical-inputs.json](manifests/historical-inputs.json) | Reproduce the documented historical release from its 712 source batches. |
| [auxiliary-inputs.json](manifests/auxiliary-inputs.json) | Restore the archived MLB game feed, daily schedule, and two raw Retrosheet event archives used for additional checks. |

## Reports from completed runs

These files record what happened in a particular build or check. For example, the Dodgers **request** above supplies the question. The **verification report** below records the checked result.

| Report | What it records |
| --- | --- |
| [verification.json](reports/verification.json) | Sample game IDs, Dodgers left- and right-handed splits, and comparisons against independent source totals. |
| [game-coverage.csv](reports/game-coverage.csv) | Spreadsheet of games by season and game type, including how many team-game play accounts agree with box-score totals. |
| [coverage-details.json](reports/coverage-details.json) | Source discrepancies, unresolved IDs, pitch-field availability, and pending inputs at report time. |
| [tracking-baseline.json](reports/tracking-baseline.json) | Previously verified team sides that the tracking checks require on the demonstration dates. |
| [tracking-2016-09-25.json](reports/tracking-2016-09-25.json) and [tracking-2025-09-28.json](reports/tracking-2025-09-28.json) | Team-by-team tracking checks on two specific dates. |
| [savant-adapter-check.json](reports/savant-adapter-check.json) | Check that the pybaseballstats download reproduced the original Savant file for a sample date. |
| [replay-results.json](reports/replay-results.json) | Results of rebuilding data, simulating a correction, rejecting a damaged candidate, and rolling back. |
| [benchmark-initial.json](reports/benchmark-initial.json) and [benchmark.json](reports/benchmark.json) | Earlier and later measurements of query speed under single-user and concurrent workloads. |
