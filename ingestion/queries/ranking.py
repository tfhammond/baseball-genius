"""Component-preserving season leaderboards with full-population qualification."""

from collections import defaultdict

from . import metrics as m
from .coverage import ranking_population_known, mapped_columns
from .service import fields, integer, projection, records


def rank(service, db, version, r, subject):
    if (
        subject["type"] != "league"
        or subject["id"] != r["competition_scope"]
        or any(
            r.get(k)
            for k in (
                "event_filters",
                "game_filters",
                "within_window_game_filters",
                "sample_ref",
                "benchmark",
            )
        )
    ):
        raise ValueError(
            "season leaderboard requires a league subject and season-only scope"
        )
    w = r["window"]
    fields(w, ("start", "end", "type"), ("start", "end"))
    lo, hi = integer(w["start"], 1800, 2200), integer(w["end"], 1800, 2200)
    if not lo <= hi < lo + 6:
        raise ValueError("leaderboard supports one to five seasons")
    group = r.get("group_by")
    if group not in (["player"], ["team"], ["player", "season"], ["team", "season"]):
        raise ValueError("unsupported leaderboard grouping")
    primary = "playerID" if group[0] == "player" else "teamID"
    d = r["domain"]
    if d == "batting" and primary == "playerID":
        table, mapping = "stats.batting_season_stints", m.BAT
    elif d == "pitching" and primary == "playerID":
        table, mapping = "stats.pitching_season_stints", m.PIT
    elif d == "team" and primary == "teamID":
        table, mapping = "stats.team_season_totals", m.TEAM_SEASON
    else:
        raise ValueError("unsupported group and domain")
    qualification = r.get("qualification")
    metrics = list(r["metrics"])
    if qualification is not None:
        fields(qualification, ("metric", "minimum"), ("metric", "minimum"))
        if qualification["metric"] not in mapping:
            raise ValueError("qualification requires an additive component")
        integer(qualification["minimum"], 0, 10000000)
        metrics.append(qualification["metric"])
    sort = r.get("sort", {"metric": metrics[0], "direction": "desc"})
    fields(sort, ("metric", "direction"), ("metric", "direction"))
    if sort["metric"] not in r["metrics"] or sort["direction"] not in ("asc", "desc"):
        raise ValueError("invalid sort")
    limit = integer(r.get("limit", 100), 1, 1000)
    keys = "yearID,teamID,lgID" + (",playerID,stint" if primary == "playerID" else "")
    leagues = ["AL", "NL"] if subject["id"] == "AL+NL" else [subject["id"]]
    mapping = mapped_columns(db, table, mapping)
    issues = []
    required = set(m.CATALOG[d][sort["metric"]].fields)
    if qualification:
        required.update(m.CATALOG[d][qualification["metric"]].fields)
    if not required.issubset(mapping):
        issues.append("unsupported_ranking_metric")
    population_known = ranking_population_known(db, d, lo, hi, leagues)
    if not population_known:
        issues.append("unresolved_ranking_population")
    if issues:
        return service._save(
            db, r, version, [], table, table, [], [], issues, sample_known=False
        )
    rows = records(
        db,
        f"select batch,{keys}"
        + projection(mapping, metrics, m.CATALOG[d])
        + f" from {table} where yearID between ? and ? and lgID in (select unnest(?)) order by {keys}",
        [lo, hi, leagues],
    )
    by_group = defaultdict(list)
    for row in rows:
        key = (row[primary], row["yearID"]) if "season" in group else (row[primary],)
        by_group[key].append(row)
    output = []
    incomplete = False
    for key, lines in sorted(by_group.items()):
        cells = m.reduce_cells(lines, m.CATALOG[d], metrics, mapping)
        if qualification:
            q = cells[qualification["metric"]]
            if q["status"] != "valid":
                incomplete = True
                continue
            if q["value"] < qualification["minimum"]:
                continue
        sort_cell = cells[sort["metric"]]
        if sort_cell["status"] in ("unsupported", "incomplete"):
            incomplete = True
        if sort_cell["value"] is not None:
            output.append(
                dict(
                    group=dict(zip(group, key)),
                    cells={k: cells[k] for k in r["metrics"]},
                )
            )
    output.sort(
        key=lambda x: x["cells"][sort["metric"]]["value"],
        reverse=sort["direction"] == "desc",
    )
    return service._save(
        db,
        r,
        version,
        rows,
        table,
        table,
        [] if incomplete else output[:limit],
        rows,
        ["unresolved_ranking_population"] if incomplete else [],
        sample_known=not incomplete,
    )
