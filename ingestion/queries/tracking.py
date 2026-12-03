"""Savant pitch actions observed for a batting team, including velocity coverage."""

from .metrics import TRACKING, reduce_cells
from .coverage import column_names, designated_side
from .service import TRACKING_ACTION_LIMIT, records

MISS = {"swinging_strike", "swinging_strike_blocked", "missed_bunt"}
SWING = MISS | {"hit_into_play", "foul", "foul_tip", "foul_bunt", "bunt_foul_tip"}
TAKE = {
    "called_strike",
    "ball",
    "blocked_ball",
    "hit_by_pitch",
    "pitchout",
    "intent_ball",
}
AUTOMATIC = {"automatic_ball", "automatic_strike"}
TYPES = set("FF SI FC SL ST CU KC CH FS FO KN EP SV CS FA SC".split())


def classified_pitch(column):
    """SQL expression for a known Savant classification, including legacy snapshots."""
    return f"nullif(nullif(upper(trim({column})), 'UN'), '')"


def pitch_cells(service, db, r, subject, issues):
    if not 2008 <= r["window"]["season"] <= 2025:
        raise ValueError("unreviewed tracking measurement era")
    side = designated_side("g", column_names(db, "core.team_games"))
    bad = db.execute(f"""select count(*) from chosen join core.team_games g using(gid,team)
                         left join tracking.outcome_coverage using(gid,team)
                         where reconciled is not true or ({side}) is null""").fetchone()[
        0
    ]
    bad += db.execute("""select count(*) from chosen join core.team_games using(gid,team)
              left join tracking.trace_coverage t on t.game_pk=core.team_games.game_pk
              and (vishome='h')=(inning_topbot='Bot') where t.numbered is not true""").fetchone()[
        0
    ]
    source = f"""from chosen c join core.team_games g using(gid,team)
                join tracking.pitches p on p.game_pk=g.game_pk and (({side})='h')=(p.inning_topbot='Bot')"""
    count = db.execute("select count(*) " + source).fetchone()[0]
    if count > service._request.remaining_pitch_rows:
        cells = {
            metric: dict(
                status="unsupported",
                value=None,
                unit=TRACKING[metric].unit,
                components={},
                denominators=[],
                missing={},
                eligible_actions=count,
                request_action_limit=TRACKING_ACTION_LIMIT,
            )
            for metric in r["metrics"]
        }
        return dict(subject=subject, cells=cells), [], ["tracking_action_limit"]
    service._request.remaining_pitch_rows -= count
    has_speed = "release_speed" in column_names(db, "tracking.pitches")
    speed_column = "p.release_speed" if has_speed else "NULL"
    rows = records(
        db,
        f"""select p.batch,g.gid,g.team,p.game_pk,p.at_bat_number,p.pitch_number,
          {classified_pitch("p.pitch_type")} as pitch_type,p.description,{speed_column} as release_speed
          {source} order by g.gid,p.at_bat_number,p.pitch_number""",
    )
    selected = []
    pitch_type = r.get("event_filters", {}).get("pitch_type")
    recognized = SWING | TAKE | AUTOMATIC
    unknown_type = False
    for index, row in enumerate(rows):
        if index % 256 == 0:
            service._check_request()
        desc = row["description"]
        physical = desc not in AUTOMATIC
        if pitch_type:
            if physical and not row["pitch_type"]:
                unknown_type = True
            if not physical or row["pitch_type"] != pitch_type:
                continue
        if desc not in recognized:
            bad += 1
        speed = row["release_speed"] if physical else None
        row.update(
            physical_pitches=int(physical),
            automatic_actions=int(not physical),
            swings=int(desc in SWING),
            misses=int(desc in MISS),
            velocity_known=int(speed is not None),
            velocity_sum=speed or 0,
        )
        selected.append(row)
    supported = set(TRACKING) - {"velocity_mph", "whiff_rate"} | {"velocity_sum"}
    if not has_speed:
        supported -= {"velocity_known", "velocity_sum"}
    gaps = ["incomplete_tracking_scope"] if bad or unknown_type else []
    if unknown_type:
        gaps.append("unknown_pitch_membership")
    cells = reduce_cells(
        selected, TRACKING, r["metrics"], supported, len(gaps) + len(issues)
    )
    return (
        dict(subject=subject, cells=cells),
        selected,
        gaps,
    )
