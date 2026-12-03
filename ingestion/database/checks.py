"""Record key and cross-table checks; keep historical data gaps visible by method."""

import json
import re

from ..queries.metrics import CATALOG


def validate(db):
    tables = {
        name
        for (name,) in db.execute(
            "select table_schema||'.'||table_name from information_schema.tables"
        ).fetchall()
    }
    if "core.chadwick" in tables:
        sources = db.execute(
            "select batch,manifest from meta.import_batches where starts_with(batch,'register-')"
        ).fetchall()
        releases = set()
        for key, manifest in sources:
            shard = key.removeprefix("register-")
            url = json.loads(manifest).get("url", "")
            match = re.fullmatch(
                r"https://raw\.githubusercontent\.com/chadwickbureau/register/([0-9a-f]{40})/data/people-([0-9a-f])\.csv",
                url,
            )
            if match is None or match[2] != shard:
                raise ValueError("register shard lacks a matching pinned release")
            releases.add(match[1])
        if len(releases) != 1 or len(sources) != 16:
            raise ValueError("incomplete or mixed Chadwick register release")
    db.execute("""create table metrics.definitions(domain varchar,name varchar,unit varchar,
                components varchar[],version integer,primary key(domain,name))""")
    db.executemany(
        "insert into metrics.definitions values(?,?,?,?,1)",
        [
            (domain, name, metric.unit, list(metric.fields))
            for domain, metrics in CATALOG.items()
            for name, metric in metrics.items()
        ],
    )
    if "core.games" in tables:
        count = db.execute(
            "select count(*)-count(distinct gid) from core.games"
        ).fetchone()[0]
        if count:
            raise ValueError("overlapping canonical game keys")
        for table in (
            "stats.team_game",
            "stats.batting_game",
            "stats.pitching_game",
            "stats.fielding_stints",
            "events.plays",
        ):
            n = db.execute(
                f"select count(*) from {table} anti join core.games using(gid)"
            ).fetchone()[0]
            if n:
                raise ValueError(f"{table} contains {n} rows without a game")
        db.execute("""insert into meta.validation_results
          select batch,'core.team_games','score_disagreements',count(*) filter(where
          (t.b_r<>case when t.team=g.hometeam then g.hruns else g.vruns end))
          from stats.team_game t join core.games g using(batch,gid) where t.stattype='value' group by batch""")
        db.execute("""insert into meta.validation_results select batch,'events.plays',
                   'unreconciled_team_games',count(*) filter(where not reconciled) from meta.game_coverage group by batch""")
    if "core.game_source_ids" in tables:
        db.execute("""insert into meta.validation_results select s.batch,'core.schedule','unmapped_final_games',
            count(*) filter(where m.gid is null) from core.schedule s left join core.game_source_ids m using(game_pk) group by s.batch""")
    if "tracking.pitches" in tables:
        n = db.execute("""select count(*) from (select game_pk,at_bat_number,pitch_number from tracking.pitches
          group by all having count(*)<>1 or game_pk is null or at_bat_number is null or pitch_number is null)""").fetchone()[
            0
        ]
        if n:
            raise ValueError("overlapping or missing pitch keys")
