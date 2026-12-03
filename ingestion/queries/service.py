"""Shared statistical service. Run in a trusted backend with one evidence root per principal."""

import hashlib
import json
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path

import duckdb

from ..acquisition.feeds import daily_games, live_fields, source_time
from ..acquisition.sources import ROOT
from ..database.snapshots import SnapshotUnavailable, identifier, open_version, pin
from . import metrics as m
from .coverage import (
    METHODS,
    TEMPLATES,
    column_names,
    designated_side,
    game_population_known,
    method_metrics,
    player_game_issue,
    relations,
    mapped_columns,
    whole_lahman_release,
)
from .evidence import FileEvidence
from .workers import WorkerPool

WORKERS = WorkerPool(4)
COMPILER_VERSION = 3
TRACKING_ACTION_LIMIT = 50_000


def records(db, sql, params=()):
    cursor = db.execute(sql, params)
    names = [d[0] for d in cursor.description]
    return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]


def fields(value, allowed, required=()):
    if (
        not isinstance(value, dict)
        or set(value) - set(allowed)
        or set(required) - set(value)
    ):
        raise ValueError(
            f"expected fields {sorted(required)}, allowed {sorted(allowed)}"
        )


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"expected integer {low} to {high}")
    return value


def projection(mapping, metrics, catalog):
    needed = {k for metric in metrics for k in catalog[metric].fields}
    parts = []
    for key, expr in mapping.items():
        if key not in needed:
            continue
        if key in ("h", "ab", "doubles", "triples", "hr") and all(
            k in mapping for k in ("h", "ab", "doubles", "triples", "hr")
        ):
            # Withhold contradictory hit components before pooling can mask a bad source row.
            h, ab, d, t, hr = [
                mapping[k] for k in ("h", "ab", "doubles", "triples", "hr")
            ]
            expr = f"case when ({h})>({ab}) or ({d})+({t})+({hr})>({h}) then null else ({expr}) end"
        parts.append(f",({expr}) as {key}")
    return "".join(parts)


def digest(rows):
    return hashlib.sha256(
        json.dumps(rows, sort_keys=True, default=str).encode()
    ).hexdigest()


def membership_state(rows, known):
    if not known:
        return "unresolved"
    return "known-nonempty" if rows else "known-empty"


class Service:
    def __init__(self, root=ROOT, *, evidence_root=None, timeout=20):
        self.timeout = timeout
        self.root = Path(root)
        self._request = threading.local()
        self.evidence = FileEvidence(
            Path(evidence_root) if evidence_root else self.root / "evidence"
        )

    @contextmanager
    def connection(self, version=None):
        with pin(self.root, version) as pinned:
            with self._worker(pinned) as opened:
                yield opened

    @contextmanager
    def _worker(self, version):
        cancel = getattr(self._request, "cancel", None)
        queued = time.monotonic()
        deadline = getattr(self._request, "deadline", None) or queued + self.timeout
        with WORKERS.acquire(cancel, min(10, max(0, deadline - queued))):
            self._request.queue_seconds = time.monotonic() - queued
            version, db = open_version(self.root, version)
            done = threading.Event()

            def interrupt():
                while not done.wait(0.05):
                    if time.monotonic() >= deadline or cancel and cancel.is_set():
                        db.interrupt()

            timer = threading.Thread(target=interrupt, daemon=True)
            timer.start()
            try:
                if cancel and cancel.is_set():
                    raise InterruptedError("cancelled")
                yield version, db
                if cancel and cancel.is_set():
                    raise InterruptedError("cancelled")
                if time.monotonic() >= deadline:
                    raise TimeoutError("execution timeout")
            finally:
                done.set()
                timer.join()
                db.close()

    def _check_request(self):
        cancel = getattr(self._request, "cancel", None)
        if cancel and cancel.is_set():
            raise InterruptedError("cancelled")
        deadline = getattr(self._request, "deadline", None)
        if deadline is not None and time.monotonic() >= deadline:
            raise TimeoutError("execution timeout")

    def describe_capabilities(self, snapshot_id=None):
        return self._run(lambda: self._capabilities(snapshot_id), None)

    def _capabilities(self, snapshot_id):
        with self.connection(snapshot_id) as (version, db):
            from .contracts import QUERY, RESEARCH, RESULT

            present = relations(db)
            available = {
                domain: {
                    name: method_metrics(db, domain, name)
                    for name, required in options.items()
                    if required <= present
                }
                for domain, options in METHODS.items()
            }
            return dict(
                snapshot_id=version,
                catalog_version=1,
                methods={
                    d: [name for name, metrics in choices.items() if metrics]
                    for d, choices in available.items()
                },
                method_metrics=available,
                contracts=dict(
                    query_stats=QUERY, analyze_events=RESEARCH, result=RESULT
                ),
                domains={
                    d: [
                        key
                        for key in m.CATALOG[d]
                        if any(key in metrics for metrics in choices.values())
                    ]
                    for d, choices in available.items()
                    if any(choices.values())
                },
                scope=records(
                    db,
                    "select batch, relation, rows, native_key from meta.dataset_scope order by batch,relation",
                ),
                templates=[
                    name for name, required in TEMPLATES.items() if required <= present
                ],
            )

    def resolve_subjects(self, name, snapshot_id=None):
        return self._run(lambda: self._resolve(name, snapshot_id), None)

    def _resolve(self, name, snapshot_id):
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100:
            raise ValueError("expected name or ID")
        with self.connection(snapshot_id) as (_, db):
            present = relations(db)
            name = name.strip()
            matches = []
            if "core.people" in present:
                matches.extend(
                    records(
                        db,
                        """select distinct 'player' as type,playerID as id,
                    concat_ws(' ',nameFirst,nameLast) as name from core.people
                    where lower(name)=lower(?) or playerID=? or lower(nameLast)=lower(?) or lower(nameGiven)=lower(?)""",
                        [name] * 4,
                    )
                )
            if "core.team_seasons" in present:
                matches.extend(
                    records(
                        db,
                        """select distinct 'team' as type,teamID as id,name from core.team_seasons
                    where lower(name)=lower(?) or teamID=? or ends_with(lower(name),' '||lower(?))""",
                        [name] * 3,
                    )
                )
            return sorted(
                matches, key=lambda row: (row["type"], row["id"], row["name"] or "")
            )

    def _save(
        self,
        db,
        request,
        version,
        sample,
        grain,
        method,
        rows,
        detail,
        issues=(),
        benchmark=None,
        comparison=(),
        *,
        sample_known=True,
    ):
        aid = uuid.uuid4().hex
        cells = [cell for row in rows for cell in row["cells"].values()]
        status = "complete"
        if issues or any(
            cell["status"] in ("incomplete", "unsupported") for cell in cells
        ):
            usable = any(
                cell["status"] in ("valid", "undefined")
                or cell.get("observed", {}).get("value") is not None
                for cell in cells
            )
            status = "partial" if usable else "unavailable"
        result = dict(
            analysis_id=aid,
            contract_version="1",
            snapshot_id=version,
            catalog_version=1,
            compiler_version=COMPILER_VERSION,
            delivery="completed",
            analysis=status,
            reasons=list(issues),
            request=request,
            effective_request={
                **request,
                "snapshot_id": version,
                "coverage_policy": request.get("coverage_policy", "strict"),
            },
            sample=dict(
                state=membership_state(sample, sample_known),
                grain=grain,
                count=len(sample),
                digest=digest(sample),
                sample_ref=aid,
            ),
            method=method,
            rows=rows,
            evidence_ref=aid,
            benchmark=benchmark,
        )
        sources = {
            row["batch"]
            for group in (sample, detail, comparison)
            for row in group
            if "batch" in row
        }
        if method.startswith("stats."):
            sources.update(
                batch
                for (batch,) in db.execute(
                    "select distinct batch from meta.dataset_scope where relation=?",
                    [method],
                ).fetchall()
            )
        result["sources"] = sorted(sources)
        kinds = {
            batch: "synthetic" if fixture else "historical"
            for batch, fixture in db.execute(
                "select batch,coalesce((manifest->>'$.synthetic')::boolean,false) from meta.import_batches"
            ).fetchall()
        }
        distinct = set(kinds.values())
        result["data_kind"] = (
            "mixed" if len(distinct) > 1 else next(iter(distinct), "unknown")
        )
        result["provenance"] = dict(
            scope="snapshot",
            contributing_batches={b: kinds.get(b, "unknown") for b in sorted(sources)},
            synthetic_batches=sorted(b for b, k in kinds.items() if k == "synthetic"),
        )
        result["steps"] = [
            "validate_request",
            "pin_snapshot",
            "select_native_sample",
            "apply_predicates",
            "pool_components",
            "evaluate_metric_cells",
        ]
        result["coverage"] = dict(
            selected_units=len(sample), detail_rows=len(detail), reasons=list(issues)
        )
        result["sample"]["requested_count"] = request.get("window", {}).get("n")
        result["sample"]["key_fields"] = (
            ["gid", "team"]
            if grain == "team_game"
            else ["game_pk", "at_bat_number"]
            if grain == "plate_appearance"
            else ["gid", "inning", "top_bot"]
            if grain == "half_inning"
            else [
                k
                for k in ("yearID", "lgID", "teamID", "playerID", "stint")
                if sample and k in sample[0]
            ]
        )
        if grain == "team_game":
            result["effective_request"].update(
                game_filters=request.get("game_filters", {}),
                within_window_game_filters=request.get(
                    "within_window_game_filters", {}
                ),
                event_filters=request.get("event_filters", {}),
                game_types=["regular"],
                cutoff_timezone="UTC",
            )
        if method == "savant_pitch":
            result["effective_request"]["velocity_era"] = (
                "pitchfx_adjusted"
                if request["window"]["season"] <= 2016
                else "statcast_out_of_hand"
            )
        self.evidence.save(
            result, sample, detail, comparison, check=self._check_request
        )
        return result

    def get_analysis_evidence(self, analysis_id, offset=0, limit=100):
        integer(offset, 0, 10000000)
        integer(limit, 1, 1000)
        doc = self.evidence.read(analysis_id, offset, limit)
        page = dict(
            result=doc["result"],
            membership=doc["membership"],
            details=doc["details"],
            offset=offset,
            membership_count=doc["counts"]["membership"],
            detail_count=doc["counts"]["details"],
            comparison=doc["comparison"],
        )
        if doc["result"].get("compiler_version", 1) < COMPILER_VERSION:
            page["coverage_notice"] = (
                "Saved under earlier coverage rules. Rerun the request before citing its statistics."
            )
        return page

    def get_current_schedule(self, day):
        day = date.fromisoformat(day).isoformat()
        path = self.root / "batches" / ("current-schedule-" + day + ".json")
        if not path.exists():
            return dict(status="unavailable", date=day)
        try:
            receipt = json.loads(path.read_text())
            feed = json.loads((self.root / receipt["file"]).read_text())
            games = daily_games(feed, day)
            age = (
                datetime.now(timezone.utc)
                - datetime.fromisoformat(receipt["retrieved"])
            ).total_seconds()
        except (OSError, KeyError, TypeError, ValueError):
            return dict(
                status="unavailable", date=day, reason="invalid_cached_schedule"
            )
        return dict(
            status="available"
            if 0 <= age <= 120 and not archived(receipt)
            else "stale",
            data_kind=feed_kind(receipt),
            date=day,
            games=games,
            retrieved=receipt["retrieved"],
        )

    def get_live_game(self, game_pk):
        return live_game(self.root, game_pk)

    def analyze_events(self, request, *, cancel=None):
        from .research import analyze

        return self._run(lambda: analyze(self, request), cancel)

    def query_stats(self, request, *, cancel=None):
        return self._run(lambda: self._query(request), cancel)

    def _run(self, operation, cancel):
        self._request.cancel = cancel
        self._request.queue_seconds = 0
        started = time.monotonic()
        self._request.deadline = started + self.timeout
        self._request.remaining_pitch_rows = TRACKING_ACTION_LIMIT
        try:
            return operation()
        except (TimeoutError, InterruptedError, duckdb.InterruptException):
            status = "cancelled" if cancel and cancel.is_set() else "timed_out"
            return dict(delivery=status, analysis="unavailable", reasons=[status])
        except duckdb.OutOfMemoryException:
            return dict(
                delivery="failed", analysis="unavailable", reasons=["memory_budget"]
            )
        except SnapshotUnavailable:
            return dict(
                delivery="completed",
                analysis="unavailable",
                reasons=["snapshot_unavailable"],
            )
        except duckdb.CatalogException:
            return dict(
                delivery="completed",
                analysis="unavailable",
                reasons=["missing_dataset"],
            )
        finally:
            self._request.cancel = None
            self._request.deadline = None
            self._request.total_seconds = time.monotonic() - started

    def last_timings(self):
        return dict(
            total=self._request.total_seconds, queue=self._request.queue_seconds
        )

    def _query(self, r):
        fields(
            r,
            (
                "contract_version",
                "snapshot_id",
                "domain",
                "metrics",
                "subjects",
                "window",
                "competition_scope",
                "group_by",
                "qualification",
                "sort",
                "limit",
                "coverage_policy",
                "game_filters",
                "within_window_game_filters",
                "event_filters",
                "benchmark",
                "sample_ref",
                "game_types",
            ),
            (
                "contract_version",
                "domain",
                "metrics",
                "subjects",
                "window",
                "competition_scope",
            ),
        )
        if (
            r["contract_version"] != "1"
            or r.get("coverage_policy", "strict") not in ("strict", "observed")
            or r.get("game_types", ["regular"]) != ["regular"]
        ):
            raise ValueError("unsupported contract, coverage policy or game types")
        for option in (
            "window",
            "game_filters",
            "within_window_game_filters",
            "event_filters",
            "benchmark",
        ):
            if option in r and not isinstance(r[option], dict):
                raise ValueError(f"{option} must be an object")
        for option in ("snapshot_id", "sample_ref"):
            if option in r:
                identifier(r[option])
        domain = r["domain"]
        if not isinstance(domain, str) or domain not in m.CATALOG:
            raise ValueError("unknown domain")
        metrics = r["metrics"]
        if (
            not isinstance(metrics, list)
            or not 1 <= len(metrics) <= 32
            or any(
                not isinstance(k, str) or k not in m.CATALOG[domain] for k in metrics
            )
        ):
            raise ValueError("unknown or empty metrics")
        subjects = r["subjects"]
        if not isinstance(subjects, list) or not 1 <= len(subjects) <= 8:
            raise ValueError("one to eight subjects required")
        if len(subjects) > 1:
            return self._multiple(r)
        subject = subjects[0]
        fields(subject, ("type", "id"), ("type", "id"))
        if (
            subject["type"] not in ("team", "player", "league")
            or not isinstance(subject["id"], str)
            or not 1 <= len(subject["id"]) <= 40
        ):
            raise ValueError("invalid subject")
        if (
            not isinstance(r["competition_scope"], str)
            or len(r["competition_scope"]) > 20
        ):
            raise ValueError("invalid competition")
        ref = (
            self.evidence.read(r["sample_ref"], series=())
            if "sample_ref" in r
            else None
        )
        version = r.get("snapshot_id")
        if ref:
            prior = ref["result"]
            if prior["sample"]["grain"] != "team_game" and (
                prior["method"]
                not in (
                    "stats.batting_season_stints",
                    "stats.pitching_season_stints",
                    "stats.team_season_totals",
                )
                or prior["request"]["domain"] != domain
                or r["window"].get("type") != "season_range"
            ):
                raise ValueError("incompatible sample grain")
            for k in (
                "subjects",
                "window",
                "competition_scope",
                "game_filters",
                "within_window_game_filters",
                "game_types",
                "benchmark",
            ):
                if prior["request"].get(k) != r.get(k):
                    raise ValueError("sample-defining request changed")
            if version and version != prior["snapshot_id"]:
                raise ValueError("snapshot conflict")
            version = prior["snapshot_id"]
        with self.connection(version) as (version, db):
            if ref:
                ref = self.evidence.read(r["sample_ref"], series=("membership",))
            window = r["window"]
            if not isinstance(window, dict):
                raise ValueError("invalid window")
            if window.get("type") == "season_range" and (
                r.get("group_by") or subject["type"] == "league"
            ):
                from .ranking import rank

                return rank(self, db, version, r, subject)
            if (
                subject["type"] == "league"
                or any(k in r for k in ("qualification", "sort", "limit"))
                or r.get("group_by", []) != []
            ):
                raise ValueError("ranking requires grouped season facts")
            if window.get("type") == "season_range":
                return self._season(db, version, r, subject, ref)
            return self._games(db, version, r, subject, ref)

    def _multiple(self, r):
        if (
            r.get("benchmark") != {"window_mode": "each_subject_last_n"}
            or r.get("window", {}).get("type") != "last_n_team_games"
        ):
            raise ValueError(
                "multiple subjects require independently resolved last-N team games"
            )
        seen = set()
        prior = (
            self.evidence.read(r["sample_ref"], series=())
            if r.get("sample_ref")
            else None
        )
        if prior:
            prior = prior["result"]
            same_subjects = prior.get("request", {}).get("subjects") == r["subjects"]
            children = prior.get("rows", [])
            if (
                prior.get("sample", {}).get("grain") != "subject_team_game"
                or not same_subjects
                or len(children) != len(r["subjects"])
                or any(
                    not isinstance(child, dict)
                    or child.get("subject") != subject
                    or "sample_ref" not in child
                    for subject, child in zip(r["subjects"], children)
                )
            ):
                raise ValueError(
                    "requires a saved multi-team sample with the same subjects"
                )
            for child in children:
                identifier(child["sample_ref"])
            if r.get("snapshot_id", prior["snapshot_id"]) != prior["snapshot_id"]:
                raise ValueError("snapshot conflict")
        version = r.get("snapshot_id") or (prior["snapshot_id"] if prior else None)
        samples, details, rows, issues = [], [], [], []
        sample_known = True
        with pin(self.root, version) as selected_version:
            for idx, subject in enumerate(r["subjects"]):
                fields(subject, ("type", "id"), ("type", "id"))
                if (
                    subject["type"] != "team"
                    or not isinstance(subject["id"], str)
                    or subject["id"] in seen
                ):
                    raise ValueError("expected distinct team subjects")
                seen.add(subject["id"])
                single = {
                    k: v for k, v in r.items() if k not in ("benchmark", "sample_ref")
                }
                single.update(subjects=[subject], snapshot_id=selected_version)
                if prior:
                    single["sample_ref"] = prior["rows"][idx]["sample_ref"]
                result = self._query(single)
                saved = self.evidence.read(
                    result["analysis_id"], series=("membership", "details")
                )
                sample_known &= result["sample"]["state"] != "unresolved"
                rows.append(dict(result["rows"][0], sample_ref=result["analysis_id"]))
                samples.extend(
                    dict(g, subject_id=subject["id"]) for g in saved["membership"]
                )
                details.extend(saved["details"])
                issues.extend(result["reasons"])
            with self.connection(selected_version) as (_, db):
                return self._save(
                    db,
                    r,
                    selected_version,
                    samples,
                    "subject_team_game",
                    result["method"],
                    rows,
                    details,
                    sorted(set(issues)),
                    sample_known=sample_known,
                )

    def _season(self, db, version, r, subject, ref=None):
        if r["domain"] == "tracking" or any(
            r.get(k)
            for k in (
                "event_filters",
                "game_filters",
                "within_window_game_filters",
                "benchmark",
            )
        ):
            raise ValueError("unsupported season/stint filter")
        w = r["window"]
        fields(w, ("type", "start", "end"), ("start", "end"))
        lo, hi = integer(w["start"], 1800, 2200), integer(w["end"], 1800, 2200)
        if lo > hi:
            raise ValueError("reversed season range")
        team = subject["type"] == "team"
        d = r["domain"]
        if d == "team" and not team:
            raise ValueError("team metrics require team")
        if team:
            table, mapping = "stats.team_season_totals", m.SEASON_TEAM_MAPPINGS[d]
            keys = "yearID,teamID,lgID"
        else:
            table, mapping = (
                ("stats.pitching_season_stints", m.PIT)
                if d == "pitching"
                else ("stats.batting_season_stints", m.BAT)
            )
            keys = "yearID,teamID,lgID,playerID,stint"
        leagues = (
            ["AL", "NL"]
            if r["competition_scope"] == "AL+NL"
            else [r["competition_scope"]]
        )
        idcol = "teamID" if team else "playerID"
        identity = "core.team_seasons" if team else "core.people"
        identity = identity if identity in relations(db) else table
        if not db.execute(
            f"select 1 from {identity} where {idcol}=? limit 1", [subject["id"]]
        ).fetchone():
            raise ValueError("unknown subject ID")
        mapping = mapped_columns(db, table, mapping)
        extra = projection(mapping, r["metrics"], m.CATALOG[d])
        rows = records(
            db,
            f"""select batch,{keys}{extra} from {table} where {idcol}=? and yearID between ? and ?
                         and lgID in (select unnest(?)) order by {keys}""",
            [subject["id"], lo, hi, leagues],
        )
        dataset = "Teams" if team else "Pitching" if d == "pitching" else "Batting"
        issues = []
        # A traded player has stints in both leagues. A one-league scope would
        # otherwise return a partial total, or a zero, marked complete.
        if db.execute(
            f"""select 1 from {table} where {idcol}=? and yearID between ? and ?
                and lgID not in (select unnest(?)) limit 1""",
            [subject["id"], lo, hi, leagues],
        ).fetchone():
            issues.append("stints_outside_scope")
        if whole_lahman_release(db, dataset):
            groups = db.execute(
                f"select count(distinct (yearID,lgID)) from {table} where lgID in (select unnest(?)) and yearID between ? and ?",
                [leagues, lo, hi],
            ).fetchone()[0]
            if groups != (hi - lo + 1) * len(leagues):
                issues.append("season_outside_imported_scope")
        elif not team:
            # A player can have additional stints in the same league and year.
            issues.append("unverified_player_stints")
        elif len({(row["yearID"], row["lgID"]) for row in rows}) != (hi - lo + 1) * len(
            leagues
        ):
            issues.append("season_outside_imported_scope")
        cells = m.reduce_cells(
            rows,
            m.CATALOG[d],
            r["metrics"],
            mapping,
            len(issues),
            observed=r.get("coverage_policy") == "observed",
        )
        sample = [{k: x[k] for k in ("batch", *keys.split(","))} for x in rows]
        if ref and (ref["result"]["method"] != table or sample != ref["membership"]):
            raise ValueError("incompatible native fact sample")
        return self._save(
            db,
            r,
            version,
            sample,
            table,
            table,
            [dict(subject=subject, cells=cells)],
            rows,
            issues,
            sample_known=not issues,
        )

    def _games(self, db, version, r, subject, ref):
        w = r["window"]
        fields(
            w,
            ("type", "n", "season", "as_of", "cutoff_mode", "start", "end", "role"),
            ("season", "type"),
        )
        season = integer(w["season"], 1871, 2200)
        window = w["type"]
        if window not in (
            "last_n_team_games",
            "date_range",
            "last_n_player_games",
            "last_n_pitcher_starts",
        ):
            raise ValueError("unsupported window")
        if window == "date_range":
            fields(w, ("type", "season", "start", "end"), ("start", "end"))
            start, end = date.fromisoformat(w["start"]), date.fromisoformat(w["end"])
            if start > end:
                raise ValueError("reversed date range")
        else:
            fields(
                w,
                ("type", "n", "season", "as_of", "cutoff_mode", "role"),
                ("n", "as_of", "cutoff_mode"),
            )
            if w["cutoff_mode"] != "completed_games_by_end_of_date":
                raise ValueError("unsupported cutoff")
            end = date.fromisoformat(w["as_of"])
            start = date(season, 1, 1)
            integer(w["n"], 1, 200)
        team = subject["type"] == "team"
        if (window == "last_n_team_games" and not team) or (
            window.startswith("last_n_p") and team
        ):
            raise ValueError("window and subject mismatch")
        for k in ("game_filters", "within_window_game_filters"):
            fields(r.get(k, {}), ("location",))
            if r.get(k, {}).get("location", "home") not in ("home", "away"):
                raise ValueError("invalid location")
        events = r.get("event_filters", {})
        fields(
            events, ("pitch_type",) if r["domain"] == "tracking" else ("pitcher_hand",)
        )
        hand = events.get("pitcher_hand")
        if r["domain"] == "tracking":
            from .tracking import TYPES

            if not team or events and events.get("pitch_type") not in TYPES:
                raise ValueError(
                    "tracking requires team batting and an approved pitch type"
                )
        elif events and (
            hand not in ("L", "R") or not team or r["domain"] != "batting"
        ):
            raise ValueError("handedness requires team batting against actual pitcher")
        if r["domain"] == "team" and not team:
            raise ValueError("expected team")
        benchmark = r.get("benchmark")
        if benchmark is not None:
            fields(
                benchmark,
                ("league_id", "exclude_subject", "window_mode"),
                ("league_id", "exclude_subject", "window_mode"),
            )
            if (
                not team
                or benchmark["window_mode"] != "anchor_subject_same_dates"
                or type(benchmark["exclude_subject"]) is not bool
                or benchmark["league_id"] not in ("AL", "NL")
            ):
                raise ValueError("invalid benchmark")
        columns = column_names(db, "core.team_games")
        designated = designated_side("t", columns)
        upper_bound = "t.final_by" if "final_by" in columns else "NULL::timestamptz"
        raw_side = "t.source_vishome" if "source_vishome" in columns else "t.vishome"
        sql = f"""select t.gid,t.team,{designated} as vishome,{raw_side} as source_vishome,
            cast(t.official_date as varchar) as date,t.number,
            cast(timezone('UTC',t.last_play_end) as varchar) as last_play_end_utc,
            cast(timezone('UTC',{upper_bound}) as varchar) as final_by_utc,
            cast(t.resumed_completion_date as varchar) as reported_resume_date,t.game_pk,ts.lgID,t.batch from core.team_games t
            join core.team_seasons ts on t.team=ts.teamIDretro and t.season=ts.yearID
            where t.season=? and t.gametype='regular' and t.official_date between ? and ?"""
        args = [season, start, end]
        ident = subject["id"]
        role = w.get("role", "any")
        allowed_roles = ("any", "batting", "pitching", "catching")
        if "role" in w and (
            window != "last_n_player_games" or role not in allowed_roles
        ):
            raise ValueError("unsupported participation role")
        if team:
            condition = "ts.teamID=?"
        else:
            if window == "last_n_pitcher_starts":
                role = "pitching_start"
            role_filter = "true" if role == "any" else "p." + role
            condition = f"""exists(select 1 from core.player_game_participation p join core.player_source_ids i
               on i.provider='retrosheet' and i.source_id=p.id where p.gid=t.gid and p.team=t.team and {role_filter} and i.player_id=?)"""
            ident = "lahman:" + ident
        leagues = (
            ["AL", "NL"]
            if r["competition_scope"] == "AL+NL"
            else [r["competition_scope"]]
        )
        issues = []
        if not game_population_known(db, season, leagues, ident if team else None):
            issues.append("schedule_unreconciled")
        if team:
            if not db.execute(
                "select 1 from core.team_seasons where teamID=? limit 1", [ident]
            ).fetchone():
                raise ValueError("unknown team ID")
        else:
            issue = player_game_issue(
                db,
                season,
                ident,
                role,
                sql + " and ts.lgID in (select unnest(?))",
                [*args, leagues],
            )
            if issue:
                issues.append(issue)

        # Recheck membership even for saved references. A saved metric's coverage
        # verdict belongs to that metric, while a saved member must still match exactly.
        selected = records(
            db,
            sql
            + " and "
            + condition
            + " and ts.lgID in (select unnest(?)) order by date desc,number desc,gid desc",
            [*args, ident, leagues],
        )
        before = r.get("game_filters", {}).get("location")
        after = r.get("within_window_game_filters", {}).get("location")
        cutoff = end.isoformat() if window != "date_range" else None
        selected, window_issues = game_window(
            selected, before, after, cutoff, w.get("n")
        )
        issues.extend(window_issues)
        if ref and selected != ref["membership"]:
            raise ValueError(
                "saved game membership differs under the current coverage rules"
            )
        row, details, scope_issues = self._game_cells(db, r, subject, selected, issues)
        rows = [row]
        bench_sample = []
        if benchmark and selected:
            dates = [s["date"] for s in selected]
            bench_sample = records(
                db,
                sql
                + " and ts.lgID=? and (?=false or ts.teamID<>?) order by date,gid,t.team",
                [
                    season,
                    min(dates),
                    max(dates),
                    benchmark["league_id"],
                    benchmark["exclude_subject"],
                    subject["id"],
                ],
            )
            bench_sample, comparison_issues = game_window(
                bench_sample, before, after, cutoff
            )
        benchmark_summary = None
        if benchmark:
            bench_issues = ["unresolved_anchor_span"] if issues else []
            if selected and not game_population_known(
                db, season, [benchmark["league_id"]]
            ):
                bench_issues.append("benchmark_population_unverified")
            if selected:
                bench_issues.extend(comparison_issues)
            comparison, detail, other = self._game_cells(
                db,
                r,
                dict(type="league", id=benchmark["league_id"]),
                bench_sample,
                bench_issues,
            )
            rows.append(comparison)
            details += detail
            scope_issues += other + bench_issues
            benchmark_summary = dict(
                count=len(bench_sample),
                digest=digest(bench_sample),
                state=membership_state(bench_sample, not bench_issues),
            )
        return self._save(
            db,
            r,
            version,
            selected,
            "team_game",
            "savant_pitch"
            if r["domain"] == "tracking"
            else "retrosheet_outcome"
            if hand
            else "retrosheet_value",
            rows,
            details,
            sorted(set(issues + scope_issues)),
            benchmark_summary,
            bench_sample,
            sample_known=not issues,
        )

    def _game_cells(self, db, r, subject, sample, issues):
        db.execute("create or replace temp table chosen(gid varchar,team varchar)")
        if sample:
            db.execute(
                "insert into chosen select unnest(?),unnest(?)",
                [[g[k] for g in sample] for k in ("gid", "team")],
            )
        d = r["domain"]
        hand = r.get("event_filters", {}).get("pitcher_hand")
        extra = []
        args = []
        if d == "tracking":
            from .tracking import pitch_cells

            return pitch_cells(self, db, r, subject, issues)
        if hand:
            mapping, source = m.EVENT, "stats.batting_events"
            clause = "join chosen c on c.gid=f.gid and c.team=f.batteam where pithand=?"
            args.append(hand)
            missing = db.execute("""select count(*) from chosen left join meta.game_coverage using(gid,team)
                               where reconciled is not true""").fetchone()[0]
            unknown = db.execute("""select count(*) from stats.batting_events f join chosen c on c.gid=f.gid and c.team=f.batteam
                                     where pithand is null or pithand not in ('L','R')""").fetchone()[
                0
            ]
            if missing or unknown:
                extra.append("incomplete_outcome_or_hand")
            keys = "f.batch,f.gid,c.team,f.pn"
        else:
            individual = subject["type"] == "player"
            method = (
                ("pitching_game" if d == "pitching" else "batting_game")
                if individual
                else "team_game"
            )
            source = "stats." + method
            mapping = m.METHOD_MAPPINGS[d][method]
            clause = "join chosen c using(gid,team) where f.stattype='value'"
            keys = "f.batch,f.gid,c.team"
            if individual:
                count = db.execute(
                    f"select count(*) from chosen left join meta.player_box_coverage using(gid,team) where {d} is not true"
                ).fetchone()[0]
                if count:
                    extra.append("player_lines_unreconciled")
                clause += " and f.id in (select source_id from core.player_source_ids where provider='retrosheet' and player_id=?)"
                args.append("lahman:" + subject["id"])
                keys += ",f.id,f.b_lp,f.b_seq" if d == "batting" else ",f.id,f.p_seq"
        mapping = mapped_columns(db, source, mapping)
        batches = sorted({row["batch"] for row in sample if "batch" in row})
        if batches:
            clause += " and f.batch in (select unnest(?))"
            args.append(batches)
        rows = records(
            db,
            f"select {keys}"
            + projection(mapping, r["metrics"], m.CATALOG[d])
            + f" from {source} f {clause} order by {keys}",
            args,
        )
        if not hand and subject["type"] != "player" and len(rows) != len(sample):
            extra.append("missing_team_box")
        cells = m.reduce_cells(
            rows,
            m.CATALOG[d],
            r["metrics"],
            mapping,
            len(issues) + len(extra),
            observed=not issues and r.get("coverage_policy") == "observed",
        )
        if hand:
            for metric in r["metrics"]:
                dependent = set(m.CATALOG[d][metric].fields) & {
                    "bb",
                    "so",
                    "sh",
                    "sf",
                    "hbp",
                    "rbi",
                }
                if dependent:
                    condition = " or ".join(
                        k + " is not true" for k in sorted(dependent)
                    )
                    gaps = db.execute(
                        "select count(*) from chosen left join meta.event_component_coverage using(gid,team) where "
                        + condition
                    ).fetchone()[0]
                    if gaps:
                        cells[metric] = m.reduce_cells(
                            rows,
                            m.CATALOG[d],
                            [metric],
                            mapping,
                            gaps,
                            observed=not issues
                            and r.get("coverage_policy") == "observed",
                        )[metric]
                        cells[metric]["unreconciled_team_games"] = gaps
        return dict(subject=subject, cells=cells), rows, extra


def game_window(games, before, after, cutoff, n=None):
    before = {"home": "h", "away": "v"}.get(before)
    after = {"home": "h", "away": "v"}.get(after)
    if before and after and before != after:
        return [], []
    if n is None:
        # A date-span benchmark has no last-N boundary to resolve first.
        before, after = before or after, None
    if before:
        games = [g for g in games if g["vishome"] in (None, before)]
    if cutoff:
        games = [
            g
            for g in games
            if not g["last_play_end_utc"] or g["last_play_end_utc"][:10] <= cutoff
        ]
    games = games[:n]
    issues = []
    if cutoff and any(
        not g["final_by_utc"] or g["final_by_utc"][:10] > cutoff for g in games
    ):
        issues.append("unknown_completion")
    if (before or after) and any(g["vishome"] is None for g in games):
        issues.append("unknown_designated_side")
    if after:
        games = [g for g in games if g["vishome"] in (None, after)]
    return games, issues


def archived(receipt):
    return receipt.get("acquisition_method") == "local_file" or receipt.get(
        "url", ""
    ).startswith("file:")


def feed_kind(receipt):
    if receipt.get("synthetic"):
        return "synthetic"
    return "archived" if archived(receipt) else "live"


def live_game(root, game_pk, max_age_seconds=120):
    integer(game_pk, 1, 2**31 - 1)
    receipt = root / "batches" / f"live-{game_pk}.json"
    if not receipt.exists():
        return dict(status="unavailable", game_pk=game_pk)
    try:
        batch = json.loads(receipt.read_text())
        game = json.loads((root / batch["file"]).read_text())
        values = live_fields(game, game_pk)
        retrieved = datetime.fromisoformat(batch["retrieved"])
        now = datetime.now(timezone.utc)
        observed = source_time(values["source_timestamp"])
        fresh = all(
            0 <= (now - stamp).total_seconds() <= max_age_seconds
            for stamp in (retrieved, observed)
        )
    except (OSError, KeyError, TypeError, ValueError):
        return dict(
            status="unavailable", game_pk=game_pk, reason="invalid_cached_live_game"
        )
    return dict(
        status="available" if fresh and not archived(batch) else "stale",
        data_kind=feed_kind(batch),
        retrieved=batch["retrieved"],
        **values,
    )
