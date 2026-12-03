# Database implementation log

## Current release

Snapshot `c02c7ff7f0304793bccd28e3268dd8e1` is schema version 3. The owner published it locally as generation 8 after rebuilding from 712 pinned receipts. Its SHA-256 is `62fe8df5299bf644ffdcadb81525f13f4a0df0bdb62882879825a70d98af8ab1`. A fresh installation activated the shared file and served all seven example requests using only its own local catalog. [Snapshot adoption](runbook.md#activate-a-shared-file)

| Checked request | Result |
| --- | --- |
| Dodgers home games on September 21, 2025, against the rest of the NL | All six comparison team-games were designated home in MLB’s schedule. |
| Relocated Washington–Toronto game 630916 | Toronto is the designated home team. The database also preserves Washington as the original Retrosheet home side. |
| Jordan Hicks in San Francisco on April 22, 2025 | His line records 15 outs and five earned runs. The team's eight earned runs and the pitchers' ten individual earned runs are recorded separately. |
| Cleveland plate appearances ending on a slider on April 5, 2025 | One total base in five at-bats. The automatic ball ending an intentional walk is a known nonmatch. |
| Derek Jeter pitching in the 2000 AL season | The known-empty sample gives zero outs and an undefined ERA. |

For the September 30, 2025 cutoff, MLB’s timecoded feeds established final status for 365 of 374 September games. A later observation established final status for the other nine. Four of those games affect the Dodgers example’s league comparison. The Dodgers’ 94 total bases in 207 at-bats are verified. The NL cell is incomplete at that cutoff. Using December 2, 2026 as the cutoff verifies the comparison over the same 277 league team-games. [Verification results](reports/verification.json)

All 49 automated tests passed. The tracking verifier retained all 30 previously verified team sides on September 28, 2025 and all 25 on September 25, 2016. The fixed workload completed 80 requests with 20 concurrent clients and zero delivery or result errors. The independent score check matched the archived Dodgers–Cubs final, 4–1. The data dictionary was checked against all 46 relations and 1,175 columns in the published file. [Coverage](coverage.md) · [Data dictionary](data-dictionary.md)

## Earlier implementation history

Execution checklist

1. Inventory the pinned runtime and providers. Acquire immutable batches and profile real files.
2. Build typed native-grain tables, coverage checks and immutable snapshot publication.
3. Exercise the service, sample reuse, research templates and saved evidence.
4. Backfill, run regression tests and concurrency measurements, then document reproducible scope.

Discovery found Python 3.12, uv.lock, DuckDB 1.5.6, Django 5.2, PostgreSQL settings and an existing modified PostgreSQL smoke script. No existing analytics, saved-analysis, model wrapper, tests, CI workflow or data extracts were found. The pinned pybaseballstats Retrosheet constants use the Chadwick register. Direct downloads preserve the exact source bytes before parsing. Local data belongs under the already ignored data/local directory.

## Demonstrated milestones

| Milestone | Executed work |
|---|---|
| M0 | Inspected the Django settings, team setup docs, pinned pybaseballstats sources and project PDFs, including the preliminary ERD and page 58 performance targets. No AI tool wrapper or conversation model exists on this branch. |
| M1 | Downloaded the Retrosheet season inventory and its archives, Lahman/Rdatasets five-table release, MLB 2025 regular schedule, September final plays, game 778563, raw event archives for 1910 and 2025, and seven Savant days. A buffered size check initially rejected valid transfers. Flushing before verification allowed the retries to complete. |
| M2 | Built typed native tables at season/stint, team-game, player-line, position-stint, ordered-play and pitch grains. Snapshot validation records unique native keys, schedule mappings, component checks and known gaps. The raw source and batch remain available. |
| M3 | Exercised 1871 team totals, a 2025 traded player, pooled rates, ordered team windows, pitcher-hand splits and a qualified NL leaderboard. |
| M4 | Independent Python CSV reductions reproduced both sides of the Dodgers/NL comparison and the two research cases. The right-hand follow-up reused the saved 20 game IDs. See [the results](reports/verification.json). |
| M5 | Added the Python service and authenticated Django JSON routes with per-user evidence storage. Archived final-feed scores, pitching outs and ER were compared with Retrosheet. Current in-progress game, real model-intent and browser delivery evaluations remain unexecuted. |
| M6 | Unit tests exercise replay, prior-snapshot access, stale publication refusal, failed candidate isolation, rollback, cancellation, numeric nulls, pitch fanout, unresolved membership and finality. Benchmark reports measure local service delivery including evidence persistence. |
| M7 | The runbook, source manifests, request files, independent verifier, coverage and benchmark reports accompany the implementation. |

The raw inventory job and per-season normalization are separate. Historical batches with conflicting keys must pass the applicable checks before admission. Use the coverage report to identify which acquired seasons are in the published file.

## Historical expansion checkpoint

All 129 Retrosheet season archives from 1897 through 2025 passed archive integrity and have per-season typed partitions. Real files required preserving batting lineup slots and fielding positions within a sequence. Identical team-roster repeats are counted before consolidation. Conflicting play or individual box keys quarantine that game for the affected dataset. For example, the 1934 batch records 20 quarantined batting observations in CAG193406102 and one malformed inn17 field. The original input remains immutable.

The 2025 schedule contains 184 distinct regular-season official dates. The tracking worker requests these by day, verifies completed downloads, and resumes from receipts. An additional 2016-09-25 PitchFX-era day and 2016 schedule were acquired. The current MLB schedule returned zero games on 2026-12-01. Historical feed 778563 supplied the final box-score demonstration.

Commands used in addition to the runbook's demonstration commands

```bash
.venv/bin/python -m ingestion.acquisition.sources --all-retro
.venv/bin/python -m ingestion.database.backfill
.venv/bin/python -m ingestion.database.backfill --start 1897 --end 1910
.venv/bin/python -m ingestion.database.backfill --start 1899 --end 1954
.venv/bin/python -m ingestion.database.backfill --start 1955 --end 1985
.venv/bin/python -m ingestion.database.backfill --start 1986 --end 2000
.venv/bin/python -m ingestion.database.backfill --start 1934 --end 1945
.venv/bin/python -m ingestion.database.backfill --start 1934 --end 1934
.venv/bin/python -m ingestion.acquisition.sources --schedule-day 2026-12-01 --tracking-season 2025
.venv/bin/python -m ingestion.acquisition.sources --day 2016-09-25 --schedule 2016
.venv/bin/python -m ingestion build --all-normalized --save-manifest data/local/all-normalized.json
.venv/bin/python -m ingestion.reports.verify
.venv/bin/python -m ingestion.reports.benchmark
.venv/bin/python -m ingestion.reports.coverage
```

The first bounded service workload ran 80 requests across 20 clients with zero errors and a maximum of 7.14 seconds. Repeated cross-source lookup work led to materialized game associations and PA outcomes. Evidence now writes fixed-size pages. Later measurements use FIFO worker admission and report queue wait separately. The target is five seconds for ordinary player/team statistics. A mixed service benchmark cannot establish browser rendering or model answer latency.

The pre-2017 overlap was checked across every team-side on 2016-09-25. Independent CSV reductions matched the supported slider counts and mean release speeds for 25 of 28 sides. The other three returned incomplete coverage, including the Dodgers. See [the results](reports/tracking-2016-09-25.json). After this check the separate earlier tracking backfill began via `python -m ingestion.acquisition.history --start 2008 --end 2024`. Its per-date receipt, partition and season status files are the resume checkpoints. This multi-hour acquisition is separate from the published historical release.

## Published database and verification

Snapshot `871de5a27cac43378a2ef54ea3f77b81` was rebuilt from 711 retained input receipts and published as generation 7. It contains 226,221 Retrosheet games and 17,022,925 ordered plays across 129 seasons, 128,598 Lahman batting stints for 1871–2025, and 723,358 Savant actions. The tracking extract covers all 184 regular-season dates in 2025 plus 2016-09-25. All 2,430 games on the 2025 regular-season schedule matched. Both research templates and the Dodgers same-sample follow-up passed independent CSV checks. The 2025-09-28 tracking check covered all 30 team sides. Consult the [coverage report](coverage.md) for limits by season and source.

The repository previously selected pybaseballstats 0.6.4 via Git revision `4ae8b00d`. The ingest group now pins the PyPI 0.6.5 release. Running `uv run --locked --group ingest python -m ingestion.acquisition.sources --refresh --day 2025-09-28` reproduced the exact bytes of the original direct download. The [receipt](reports/savant-adapter-check.json) records the version, URL, size and both checksums.

All 32 automated tests passed and Django reported no system-check issues. With the published snapshot and a warmed request mix, the single-client maximum was 0.88 seconds. Twenty concurrent clients completed 80 service requests with zero errors or cancellations, a p95 of 2.56 seconds and a maximum of 3.60 seconds. [Benchmark detail](reports/benchmark.json)

At 01:44 UTC on 2026-12-02 the historical worker had normalized at least 114 of 185 requested 2024 dates with zero failures recorded. Expansion through the older seasons remains pending. The live checkpoint is `data/local/analytics/history/2024.json`. To resume and subsequently publish the expanded scope after reviewing its manifest and coverage, run the following from the repository root.

```bash
uv run --locked --group ingest python -m ingestion.acquisition.history --start 2008 --end 2024
candidate=$(uv run --locked python -m ingestion.database.tracking_refresh --save-manifest data/local/expanded.json)
uv run --locked python -m ingestion publish "$candidate"
uv run --locked python -m ingestion validate
uv run --locked python -m ingestion.reports.coverage
```

## Coverage fixes

The service checks the requested league and seasons before publishing a leaderboard and checks a benchmark's league separately from the selected team. A local batting excerpt can supply an observed value for its imported stints. The strict season total and the league ranking require evidence that their populations are complete.

The following cases exercise the distinction between membership and measurement.

| Request | Checked behavior |
| --- | --- |
| Rank the 2025 NL by SLG using the two Bader fixture rows | The leaderboard is unavailable. The observed player calculation across both leagues is 201 total bases in 448 at-bats. |
| Boston game count for June 1–10, 1910 with an NL comparison | Boston has eight games. Unverified NL team totals withhold the comparison. |
| Bader batting for January 1–5, 2025 | The verified schedule and player identity give a known-empty window and zero at-bats. |
| Dodgers tracking for March 18, 2025 on the demo manifest | The selected game remains available for Retrosheet walk analysis when its Savant extract is missing. |
| Yamamoto batting appearances through March 18, 2025 | His pitching-only game produces a known-empty batting window and zero at-bats. All 2,076 value-variant 2025 batting lines with a lineup slot and zero PA retain their batting role. |
| Colorado plate appearances containing a knuckleball in game 778560 | An unclassified pitch leaves membership unresolved. Other pitches confirm 16 at-bats for the slider request on the same team and game. |
| New York leadoff-walk analysis in NYA190408310 | The walk totals disagree with the box score. The service withholds both the qualifying count and mean. |

All seven example requests passed on the historical release and on a separate offline build from the 393-input demo manifest. Tracking refreshes use the same builder as a clean build. A checksum mismatch during replay leaves the accepted receipt in place. The regression suite also checks missing pitch keys, stale source URLs, postponed games and the previous rollback target.
