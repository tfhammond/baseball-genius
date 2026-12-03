"""Render observed coverage for the currently published artifact and local checkpoints."""

import csv

from .benchmark import DOCS
from ..database.snapshots import ROOT, normalized_years, open_version
from ..acquisition.sources import write_json
from ..queries.coverage import column_names, relations


def ranges(numbers):
    numbers = sorted(set(numbers))
    groups = []
    for number in numbers:
        if groups and number == groups[-1][-1] + 1:
            groups[-1].append(number)
        else:
            groups.append([number])
    return (
        ", ".join(str(g[0]) if len(g) == 1 else f"{g[0]}–{g[-1]}" for g in groups)
        or "none"
    )


def main():
    version, db = open_version(ROOT)
    (DOCS / "reports").mkdir(parents=True, exist_ok=True)
    present = relations(db)
    published = (
        [y for (y,) in db.execute("select distinct season from core.games").fetchall()]
        if "core.games" in present
        else []
    )
    fetched = [
        int(f.stem[-4:]) for f in (ROOT / "batches").glob("retrosheet-[0-9]*.json")
    ]
    accepted = normalized_years(ROOT)
    native = (
        db.execute(
            """select min(yearID),max(yearID),count(*) from stats.batting_season_stints"""
        ).fetchone()
        if "stats.batting_season_stints" in present
        else None
    )
    counts = db.execute(
        "select relation,sum(rows)::bigint from meta.dataset_scope group by relation order by relation"
    ).fetchall()
    game_sets = {"core.team_games", "meta.game_coverage"} <= present
    cols = (
        db.execute("""select g.season,g.gametype,count(distinct g.gid) as games,count(*) as team_games,
              count(*) filter(where c.reconciled) as event_reconciled from core.team_games g
              left join meta.game_coverage c using(gid,team) group by all order by season,gametype""")
        if game_sets
        else None
    )
    with (DOCS / "reports" / "game-coverage.csv").open("w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(
            ["season", "gametype", "games", "team_games", "event_reconciled"]
        )
        if cols is not None:
            writer.writerows(cols.fetchall())
    tracking = None
    if "tracking.pitches" in present:
        fields = column_names(db, "tracking.pitches")
        day = "game_date" if "game_date" in fields else "substr(batch,8)"
        tracking = db.execute(
            f"select min({day}),max({day}),count(distinct {day}),count(*) from tracking.pitches"
        ).fetchone()
        speeds = (
            db.execute("select count(release_speed) from tracking.pitches").fetchone()[
                0
            ]
            if "release_speed" in fields
            else None
        )
    batches = db.execute(
        "select batch from meta.import_batches order by batch"
    ).fetchall()
    released = {x[0] for x in batches}
    savant_fetched = sorted(p.stem for p in (ROOT / "batches").glob("savant-*.json"))
    tracking_pending = [k for k in savant_fetched if k not in released]
    report = [
        f"# Published coverage\n\nSnapshot `{version}`.",
        f"Retrosheet acquired seasons ({len(fetched)}): {ranges(fetched)}.",
        f"Retrosheet normalized checkpoints ({len(accepted)}): {ranges(accepted)}.",
        f"Retrosheet published seasons ({len(published)}): {ranges(published)}."
        if "core.games" in present
        else "Retrosheet game coverage is unavailable.",
        f"Acquired seasons awaiting normalization: {ranges(set(fetched) - set(accepted))}.",
        f"Normalized seasons awaiting publication: {ranges(set(accepted) - set(published))}.",
        f"Lahman batting contains {native[2]:,} native stint records over {native[0]}–{native[1]}. Source league, team, stint and nullable components determine which queries are supported."
        if native
        else "Lahman batting is unavailable.",
        f"Savant contains {tracking[3]:,} actions over {tracking[2]} imported days ({tracking[0]} to {tracking[1]}). {len(tracking_pending)} downloaded days are outside this snapshot."
        if tracking
        else "Savant tracking is unavailable.",
        (
            f"Release speed is populated on {speeds:,} rows."
            if speeds is not None
            else "Release speed is unavailable."
        )
        if tracking
        else "",
        "The [game coverage table](reports/game-coverage.csv) lists observed games, team-games and team-games passing the ordered account and batting-component checks by season and game type. Field-level pitch counts and any failed checks are recorded in [coverage-details.json](reports/coverage-details.json).",
        "| Native relation | Imported rows |\n|---|---:|\n"
        + "\n".join(f"| {name} | {n:,} |" for name, n in counts),
    ]
    (DOCS / "coverage.md").write_text("\n\n".join(filter(None, report)) + "\n")
    result = dict(
        snapshot=version,
        rejected_or_pending=sorted(set(fetched) - set(accepted)),
        tracking_pending=tracking_pending,
    )
    sections = dict(
        fields="meta.field_coverage",
        discrepancies="meta.validation_results",
        native_seasons="core.team_seasons",
        tracking="tracking.outcome_coverage",
        unresolved_ids="meta.identity_exceptions",
    )
    result["game_coverage"] = "available" if game_sets else "unavailable"
    for name, sql in dict(
        fields="from meta.field_coverage order by batch",
        discrepancies="select * from meta.validation_results where violations>0 order by all",
        native_seasons="select yearID,lgID,count(*) as team_seasons from core.team_seasons group by all order by all",
        tracking="select count(*) as eligible_team_games,count(*) filter(where reconciled) as reconciled from tracking.outcome_coverage",
        unresolved_ids="select batch,count(*) as unresolved from meta.identity_exceptions group by all order by all",
    ).items():
        if sections[name] not in present:
            result[name] = dict(status="unavailable", relation=sections[name])
            continue
        cursor = db.execute(sql)
        result[name] = dict(
            status="available",
            columns=[d[0] for d in cursor.description],
            rows=cursor.fetchall(),
        )
    write_json(DOCS / "reports" / "coverage-details.json", result)
    db.close()


if __name__ == "__main__":
    main()
