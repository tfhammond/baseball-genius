"""Evidence required to claim that a season or game population is complete."""

from ..acquisition.sources import lahman_urls
from . import metrics as m


def relations(db):
    return {
        row[0]
        for row in db.execute(
            "select table_schema||'.'||table_name from information_schema.tables"
        ).fetchall()
    }


def column_names(db, table):
    return {
        c[0].lower() for c in db.execute(f"select * from {table} limit 0").description
    }


def designated_side(alias, columns):
    if "source_vishome" in columns:
        return f"{alias}.vishome"
    # Earlier snapshots stored only the Retrosheet ordering.
    return f"""case when not exists (select 1 from core.games raw where raw.gid={alias}.gid
               and try_cast(raw.htbf as boolean) is true) then {alias}.vishome end"""


def mapped_columns(db, table, mapping):
    columns = column_names(db, table)
    dependencies = {
        "1": set(),
        m.PITCH_BOX["gs"]: {"p_seq", "p_gs"},
        m.EVENT["h"]: {"single", "double", "triple", "hr"},
    }
    return {
        key: expr
        for key, expr in mapping.items()
        if dependencies.get(expr, {expr.lower()}) <= columns
    }


def method_metrics(db, domain, name):
    if domain == "tracking":
        columns = column_names(db, "tracking.pitches")
        if (
            not {
                "batch",
                "game_pk",
                "at_bat_number",
                "pitch_number",
                "inning_topbot",
                "pitch_type",
                "description",
            }
            <= columns
        ):
            return []
        return [
            metric
            for metric in m.TRACKING
            if not metric.startswith("velocity_") or "release_speed" in columns
        ]
    supported = mapped_columns(db, "stats." + name, m.METHOD_MAPPINGS[domain][name])
    return [
        metric
        for metric, definition in m.CATALOG[domain].items()
        if set(definition.fields) <= supported.keys()
    ]


def whole_lahman_release(db, dataset):
    # Local excerpts can use exactly the same column names and batch key as the release.
    return bool(
        db.execute(
            """select 1 from meta.import_batches
           where batch=? and (manifest->>'$.url') in (?,?)
             and coalesce(manifest->>'$.acquisition_method','') <> 'local_file'
             and coalesce(manifest->>'$.synthetic','false') <> 'true'""",
            ["lahman-" + dataset, *lahman_urls(dataset)],
        ).fetchone()
    )


def game_population_known(db, season, leagues, team=None):
    # The schedule-to-Retrosheet join can establish identity for an imported game.
    # Season team totals provide an independent inventory, including omitted games.
    if team is None and not whole_lahman_release(db, "Teams"):
        return False
    rows = db.execute(
        """select s.lgID, bool_and(c.verified is true)
           from core.team_seasons s left join meta.season_team_coverage c
             on c.season=s.yearID and c.team=s.teamIDretro and c.lgID=s.lgID
           where s.yearID=? and s.lgID in (select unnest(?)) and (? is null or s.teamID=?)
           group by s.lgID""",
        [season, leagues, team, team],
    ).fetchall()
    return (
        bool(rows)
        and all(ok for _, ok in rows)
        and (team is not None or len(rows) == len(leagues))
    )


def ranking_population_known(db, domain, lo, hi, leagues):
    dataset = {"team": "Teams", "batting": "Batting", "pitching": "Pitching"}[domain]
    if not whole_lahman_release(db, "Teams") or not whole_lahman_release(db, dataset):
        return False
    if domain == "batting":
        inventory = """select yearID,lgID,
            ab_reconciled and h_reconciled and hr_reconciled as verified from meta.season_stint_coverage"""
    elif domain == "pitching":
        inventory = """select t.yearID,t.lgID,
            count(p.IPouts)=count(*) and sum(p.IPouts)=t.IPouts as verified
            from stats.team_season_totals t left join stats.pitching_season_stints p using(yearID,teamID,lgID)
            group by t.yearID,t.teamID,t.lgID,t.IPouts"""
    else:
        inventory = "select yearID,lgID,true as verified from stats.team_season_totals"
    groups, verified = db.execute(
        f"""select count(distinct (yearID,lgID)),bool_and(verified is true)
            from ({inventory}) where yearID between ? and ? and lgID in (select unnest(?))""",
        [lo, hi, leagues],
    ).fetchone()
    return groups == (hi - lo + 1) * len(leagues) and verified is True


def player_appearances_known(db, season, retro_ids, role):
    # Retrosheet's roster counts include the postseason. Reconcile games on that
    # same basis before using the dated box scores to establish an absence.
    expected, observed = {
        "pitching": ("g_p", "p.pitching"),
        "pitching_start": ("g_sp", "p.pitching_start"),
        "catching": ("g_c", "p.catching"),
    }.get(role, ("g", "true"))
    return (
        db.execute(
            f"""with observed as (
            select p.id,p.team,count(*) filter(where {observed}) as games from core.player_game_participation p
            join core.games g using(gid) where g.season=? and p.id in (select unnest(?))
            group by p.id,p.team
        ), expected as (
            select id,team,try_cast({expected} as integer) as games from core.rosters
            where batch=? and id in (select unnest(?))
        ) select bool_and(expected.games is not null and expected.games=coalesce(observed.games,0))
          from expected full join observed using(id,team)""",
            [season, retro_ids, f"retrosheet-{season}", retro_ids],
        ).fetchone()[0]
        is True
    )


def player_game_issue(db, season, ident, role, scope_sql, scope_args):
    identities = db.execute(
        "select provider,source_id from core.player_source_ids where player_id=?",
        [ident],
    ).fetchall()
    if not identities:
        raise ValueError("unknown player ID")
    if not db.execute(f"select exists({scope_sql})", scope_args).fetchone()[0]:
        return None
    retro_ids = [
        source_id for provider, source_id in identities if provider == "retrosheet"
    ]
    if not retro_ids or not player_appearances_known(db, season, retro_ids, role):
        return "incomplete_participation"
    if role == "batting":
        if db.execute("select schema_version from meta.snapshot").fetchone()[0] < 2:
            return "unverified_batting_role"
        missing = db.execute(
            f"""select count(*) from ({scope_sql}) g join core.player_game_participation p using(gid,team)
                left join meta.player_box_coverage b using(gid,team)
                where p.id in (select unnest(?)) and b.batting is not true""",
            [*scope_args, retro_ids],
        ).fetchone()[0]
        if missing:
            return "unverified_batting_role"
    return None


GAME_TABLES = {"core.team_games", "core.team_seasons", "meta.season_team_coverage"}
PLAYER_TABLES = GAME_TABLES | {
    "core.player_source_ids",
    "core.player_game_participation",
    "core.games",
    "core.rosters",
    "meta.player_box_coverage",
}
PITCH_TEMPLATE_TABLES = {
    "core.team_games",
    "tracking.plate_appearances",
    "tracking.outcome_coverage",
}

METHODS = {
    "batting": {
        "batting_season_stints": {"stats.batting_season_stints"},
        "team_season_totals": {"stats.team_season_totals"},
        "team_game": GAME_TABLES | {"stats.team_game"},
        "batting_game": PLAYER_TABLES | {"stats.batting_game"},
        "batting_events": GAME_TABLES
        | {
            "stats.batting_events",
            "meta.game_coverage",
            "meta.event_component_coverage",
        },
    },
    "pitching": {
        "pitching_season_stints": {"stats.pitching_season_stints"},
        "team_season_totals": {"stats.team_season_totals"},
        "team_game": GAME_TABLES | {"stats.team_game"},
        "pitching_game": PLAYER_TABLES | {"stats.pitching_game"},
    },
    "team": {
        "team_season_totals": {"stats.team_season_totals"},
        "team_game": GAME_TABLES | {"stats.team_game"},
    },
    "tracking": {
        "pitches": GAME_TABLES
        | {"tracking.pitches", "tracking.outcome_coverage", "tracking.trace_coverage"}
    },
}
TEMPLATES = {
    "contains_pitch": PITCH_TEMPLATE_TABLES | {"tracking.pitches"},
    "ends_with_pitch": PITCH_TEMPLATE_TABLES,
    "runs_after_leadoff_walk": {
        "core.team_games",
        "events.plays",
        "meta.game_coverage",
        "meta.event_component_coverage",
    },
}
