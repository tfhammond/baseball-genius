"""Reviewed named templates over explicitly selected team-games."""

from . import metrics as m
from .coverage import column_names, designated_side
from ..database.snapshots import identifier
from .service import COMPILER_VERSION, fields, records
from .tracking import TYPES, classified_pitch


def analyze(service, r):
    fields(
        r,
        (
            "contract_version",
            "snapshot_id",
            "template",
            "sample_ref",
            "games",
            "pitch_type",
            "include_intentional",
            "metrics",
        ),
        ("contract_version", "template"),
    )
    if r["contract_version"] != "1" or ("sample_ref" in r) == ("games" in r):
        raise ValueError("expected one game sample or list")
    if "metrics" in r and (
        not isinstance(r["metrics"], list)
        or not 1 <= len(r["metrics"]) <= 32
        or any(not isinstance(k, str) or k not in m.BATTING for k in r["metrics"])
    ):
        raise ValueError("expected one to 32 batting metrics")
    version = identifier(r["snapshot_id"]) if "snapshot_id" in r else None
    if "sample_ref" in r:
        saved = service.evidence.read(r["sample_ref"], series=())
        result = saved["result"]
        if (
            result["sample"]["grain"] != "team_game"
            or result["sample"]["state"] == "unresolved"
            or saved["counts"]["membership"] > 500
            or version
            and version != result["snapshot_id"]
        ):
            raise ValueError(
                "requires a resolved sample of at most 500 team-games on the same snapshot"
            )
        if result.get("compiler_version", 1) < COMPILER_VERSION:
            raise ValueError(
                "rerun the saved query to verify membership under the current coverage rules"
            )
        version = result["snapshot_id"]
    with service.connection(version) as (version, db):
        if "sample_ref" in r:
            members = service.evidence.read(
                r["sample_ref"], limit=500, series=("membership",)
            )
            games = [[g["gid"], g["team"]] for g in members["membership"]]
        else:
            games = r["games"]
        if (
            not isinstance(games, list)
            or len(games) > 500
            or any(
                not isinstance(g, list)
                or len(g) != 2
                or any(not isinstance(x, str) or not 1 <= len(x) <= 40 for x in g)
                for g in games
            )
        ):
            raise ValueError("invalid team-game sample")
        if len({tuple(g) for g in games}) != len(games):
            raise ValueError("repeated team-game")
        db.execute("create or replace temp table chosen(gid varchar,team varchar)")
        if games:
            db.execute(
                "insert into chosen select unnest(?),unnest(?)", list(zip(*games))
            )
        if db.execute(
            "select count(*) from chosen anti join core.team_games using(gid,team)"
        ).fetchone()[0]:
            raise ValueError("unknown team-game")
        template = r["template"]
        issues = []
        if template == "runs_after_leadoff_walk":
            if (
                any(k in r for k in ("metrics", "pitch_type"))
                or type(r.get("include_intentional")) is not bool
            ):
                raise ValueError("specify intentional-walk policy")
            gaps = db.execute("""select count(*) from chosen left join meta.game_coverage using(gid,team)
                              left join meta.event_component_coverage using(gid,team)
                              where reconciled is not true or bb is not true""").fetchone()[
                0
            ]
            if gaps:
                issues.append("unreconciled_walk_sequence")
            rows = records(
                db,
                """with stream as (
                select p.*,min(pn) filter(where pa=1) over(partition by p.gid,inning,top_bot) as anchor
                from events.plays p join chosen c on p.gid=c.gid and p.batteam=c.team
              ) select batch,gid,batteam,inning,top_bot,anchor,
                max(walk) filter(where pn=anchor) as leadoff_walk,
                max(iw) filter(where pn=anchor) as intentional,
                sum(case when pn>anchor then runs else 0 end)::bigint as subsequent_runs
                from stream where anchor is not null group by all
                order by gid,inning,top_bot""",
            )
            if any(
                row["leadoff_walk"] not in (0, 1)
                or (
                    row["leadoff_walk"] == 1
                    and not r["include_intentional"]
                    and row["intentional"] not in (0, 1)
                )
                for row in rows
            ):
                issues.append("unknown_leadoff_walk_classification")
            rows = [
                row
                for row in rows
                if row["leadoff_walk"] == 1
                and (r["include_intentional"] or row["intentional"] == 0)
            ]
            total = sum(x["subsequent_runs"] for x in rows)
            cells = {
                k: dict(
                    value=None if issues else v,
                    status="incomplete"
                    if issues
                    else "undefined"
                    if v is None
                    else "valid",
                    components=dict(
                        qualifying_halves=None if issues else len(rows),
                        subsequent_runs=None if issues else total,
                    ),
                )
                for k, v in dict(
                    qualifying_halves=len(rows),
                    subsequent_runs=total,
                    mean=total / len(rows) if rows else None,
                ).items()
            }
            grain = "half_inning"
        elif template in ("contains_pitch", "ends_with_pitch"):
            pitch = r.get("pitch_type")
            metrics = list(dict.fromkeys(r.get("metrics", ["slg"])))
            supported = "pa ab h doubles triples hr bb hbp sf sh so".split()
            if pitch not in TYPES or "include_intentional" in r:
                raise ValueError("unsupported pitch predicate or metric")
            side = designated_side("g", column_names(db, "core.team_games"))
            gaps = db.execute(f"""select count(*) from chosen join core.team_games g using(gid,team)
                              left join tracking.outcome_coverage using(gid,team)
                              where reconciled is not true or ({side}) is null""").fetchone()[
                0
            ]
            if gaps:
                issues.append("unreconciled_tracking_outcomes")
            pitch_trace = ""
            if template == "contains_pitch":
                known_type = classified_pitch("p.pitch_type")
                pitch_trace = f"""join (
                    select p.game_pk,p.at_bat_number,
                    bool_or({known_type}=? and p.description not in ('automatic_ball','automatic_strike')) as matched,
                    bool_and(p.description is not null and (p.description in ('automatic_ball','automatic_strike')
                             or {known_type} is not null)) as typed
                    from tracking.pitches p join (
                        select distinct game_pk from core.team_games join chosen using(gid,team)
                    ) games using(game_pk) group by p.game_pk,p.at_bat_number
                ) trace using(game_pk,at_bat_number)"""
                predicate = (
                    "case when matched then true when numbered and typed then false end"
                )
            else:
                predicate = f"""case when description in ('automatic_ball','automatic_strike') then false
                                     when description is not null then {classified_pitch("terminal_type")}=? end"""
            rows = records(
                db,
                f"""select a.batch,g.gid,g.team,a.game_pk,a.at_bat_number,1 as pa,ab,h,doubles,triples,hr,bb,hbp,sf,sh,so,
                    {predicate} as member from tracking.plate_appearances a {pitch_trace}
                    join core.team_games g on g.game_pk=a.game_pk and (({side})='h')=(a.inning_topbot='Bot')
                    join chosen c using(gid,team) order by g.gid,a.at_bat_number""",
                [pitch],
            )
            if any(x["member"] is None for x in rows):
                issues.append("unknown_pitch_membership")
            rows = [x for x in rows if x["member"] is True]
            cells = m.reduce_cells(rows, m.BATTING, metrics, supported, len(issues))
            grain = "plate_appearance"
        else:
            raise ValueError("unknown template")
        return service._save(
            db,
            r,
            version,
            rows,
            grain,
            template,
            [dict(cells=cells)],
            rows,
            ["unresolved_research_scope", *issues] if issues else [],
            sample_known=not issues,
        )
