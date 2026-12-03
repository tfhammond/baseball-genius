"""Convert pinned source bytes to typed tables. The batch and native keys identify each row."""

import csv
import json
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

from ..acquisition.sources import completed_regular_game, final_observation, sha

LAHMAN = {
    "Batting": ("stats.batting_season_stints", "playerID yearID stint teamID lgID"),
    "Pitching": ("stats.pitching_season_stints", "playerID yearID stint teamID lgID"),
    "Fielding": (
        "stats.fielding_season_stints",
        "playerID yearID stint teamID lgID POS",
    ),
    "Teams": ("stats.team_season_totals", "yearID teamID lgID"),
    "People": ("core.people", "playerID"),
}
RETRO = {
    "gameinfo": ("core.games", "gid"),
    "allplayers": ("core.rosters", "batch id team"),
    "batting": ("stats.batting_game", "gid team id stattype b_lp b_seq"),
    "pitching": ("stats.pitching_game", "gid team id stattype"),
    "fielding": ("stats.fielding_stints", "gid team id d_seq d_pos stattype"),
    "teamstats": ("stats.team_game", "gid team stattype"),
    "plays": ("events.plays", "gid pn"),
}
# Reviewed MLB Stats API team IDs and Retrosheet codes for 2025.
TEAM_2025 = dict(
    zip(
        (
            108,
            109,
            110,
            111,
            112,
            113,
            114,
            115,
            116,
            117,
            118,
            119,
            120,
            121,
            133,
            134,
            135,
            136,
            137,
            138,
            139,
            140,
            141,
            142,
            143,
            144,
            145,
            146,
            147,
            158,
        ),
        "ANA ARI BAL BOS CHN CIN CLE COL DET HOU KCA LAN WAS NYN ATH PIT SDN SEA SFN SLN TBA TEX TOR MIN PHI ATL CHA MIA NYA MIL".split(),
        strict=True,
    )
)


def quote(name):
    if not re.fullmatch(r"[A-Za-z0-9_]+", name):
        raise ValueError(f"unexpected column {name!r}")
    return '"' + name + '"'


def columns(table, header):
    ints = set()
    floats = set()
    if table.startswith("stats.") and "gid" not in header:
        text = set(
            "playerID teamID lgID POS franchID divID DivWin WCWin LgWin WSWin name park teamIDBR teamIDlahman45 teamIDretro".split()
        )
        floats.update("BAOpp ERA FP".split())
        ints.update(set(header) - text - floats)
    elif table.startswith("stats."):
        ints.update(
            c
            for c in header
            if re.fullmatch(r"[bpd]_.*|inn\d+|lob|win|loss|tie|number", c)
        )
    elif table == "core.games":
        ints.update("season number hruns vruns".split())
    elif table == "events.plays":
        ints.update(
            "pn inning top_bot pa ab single double triple hr walk iw k sh sf hbp runs rbi outs_pre outs_post".split()
        )
    elif table == "tracking.pitches":
        ints.update(
            "game_year at_bat_number pitch_number inning outs_when_up balls strikes".split()
        )
        floats.update("release_speed launch_speed launch_angle".split())
    for name in header:
        field = quote(name)
        if name in ints or name in floats:
            sql_type = "INTEGER" if name in ints else "DOUBLE"
            value = f"nullif({field}, '?')"
            if re.fullmatch(r"inn\d+", name):
                value = f"nullif(nullif(lower({value}), 'x'), 'c')"
            # Malformed historical line-score cells are unavailable. Preserve raw
            # observations; the reviewed published game totals are separate fields.
            cast = "try_cast" if re.fullmatch(r"inn\d+", name) else "cast"
            yield f"{cast}({value} as {sql_type}) as {field}"
        else:
            yield field


def load_csv(db, path, table, key, batch):
    with path.open(encoding="utf-8-sig", errors="replace") as inp:
        header = next(csv.reader(inp))
    if len(set(c.lower() for c in header)) != len(header):
        raise ValueError(f"duplicate header in {batch}")
    db.execute(
        "create or replace temp table incoming as select ?::varchar as batch,"
        + ",".join(columns(table, header))
        + " from read_csv(?,header=true,all_varchar=true,sample_size=1000,strict_mode=true)",
        [batch, str(path)],
    )
    if table == "stats.team_game":
        inning_columns = [c for c in header if re.fullmatch(r"inn\d+", c)]
        if inning_columns:
            diagnostics = ",".join(
                f"count(*) filter(where try_cast({c} as integer) is null and lower({c}) not in ('?','x','c'))"
                for c in inning_columns
            )
            counts = db.execute(
                "select " + diagnostics + " from read_csv(?,all_varchar=true)",
                [str(path)],
            ).fetchone()
            for name, n in zip(inning_columns, counts):
                if n:
                    db.execute(
                        "insert into meta.validation_results values(?,?,?,?)",
                        [batch, table, "malformed_" + name, n],
                    )
    if table == "core.rosters":
        # Some Negro Leagues files repeat the identical team-season roster entry.
        # Compare every field. Different observations of the same identity still fail.
        before = db.execute("select count(*) from incoming").fetchone()[0]
        db.execute(
            "create or replace temp table incoming as select distinct * from incoming"
        )
        after = db.execute("select count(*) from incoming").fetchone()[0]
        db.execute(
            "insert into meta.validation_results values (?,?,?,?)",
            [batch, table, "identical_roster_copies", before - after],
        )
    keys = [quote(k) for k in key.split()]
    duplicates = db.execute(
        "select "
        + ",".join(keys)
        + ",count(*) from incoming group by all having count(*)>1 limit 1"
    ).fetchone()
    if duplicates and table in (
        "events.plays",
        "stats.batting_game",
        "stats.fielding_stints",
        "stats.pitching_game",
    ):
        # Keep the entire disputed game/account in the immutable extract. Never choose
        # an arbitrary line or construct an ordinal to force a unique play sequence.
        db.execute(
            "create or replace temp table disputed as select distinct gid from (select "
            + ",".join(keys)
            + " from incoming group by all having count(*)>1)"
        )
        db.execute(
            "insert into meta.validation_results select ?,?, 'quarantined_game/'||gid,count(*) "
            "from incoming join disputed using(gid) group by gid",
            [batch, table],
        )
        db.execute("delete from incoming where gid in (select gid from disputed)")
    elif duplicates:
        raise ValueError(f"{batch} {table} conflicting key {duplicates}")
    n = db.execute("select count(*) from incoming").fetchone()[0]
    if not n and table != "events.plays":
        raise ValueError(f"empty {batch} {table}")
    db.execute(f"create table if not exists {table} as from incoming limit 0")
    db.execute(f"insert into {table} by name select * from incoming")
    db.execute(
        "insert into meta.dataset_scope values (?,?,?,?,?)",
        [batch, table, n, key, json.dumps(header)],
    )
    db.execute(
        "insert into meta.validation_results values (?,?,?,?)",
        [batch, table, "duplicate_native_keys", 0],
    )
    db.execute("drop table incoming")


def import_file(db, root, receipt):
    batch = receipt["key"]
    path = root / receipt["file"]
    if sha(path) != receipt["sha256"]:
        raise ValueError(f"checksum mismatch for {batch}")
    db.execute(
        "insert into meta.import_batches values (?,?,?)",
        [batch, receipt["sha256"], json.dumps(receipt)],
    )
    provider, scope = batch.split("-", 1)
    if provider == "lahman":
        load_csv(db, path, *LAHMAN[scope], batch)
    elif provider == "retrosheet":
        with zipfile.ZipFile(path) as z, tempfile.TemporaryDirectory(dir=root) as tmp:
            for dataset, (table, key) in RETRO.items():
                with z.open(scope + dataset + ".csv") as source:
                    local = Path(tmp) / "table.csv"
                    with local.open("wb") as out:
                        shutil.copyfileobj(source, out)
                    load_csv(db, local, table, key, batch)
    elif provider == "register":
        load_csv(db, path, "core.chadwick", "key_uuid", batch)
    elif provider == "savant":
        load_csv(
            db, path, "tracking.pitches", "game_pk at_bat_number pitch_number", batch
        )
    elif provider == "schedule":
        games = {}
        for day in json.loads(path.read_text())["dates"]:
            for g in day["games"]:
                if completed_regular_game(g):
                    sides = [g["teams"][s] for s in ("home", "away")]
                    if not 2008 <= int(scope) <= 2025:
                        raise ValueError(
                            "modern MLB franchise crosswalk applies to 2008–2025"
                        )
                    team_codes = dict(TEAM_2025)
                    if int(scope) < 2025:
                        team_codes[133] = "OAK"
                    if int(scope) < 2012:
                        team_codes[146] = "FLO"
                    row = (
                        str(g["gamePk"]),
                        g["officialDate"],
                        *(team_codes[s["team"]["id"]] for s in sides),
                        *(s["score"] for s in sides),
                        g["gameNumber"],
                        batch,
                    )
                    if games.setdefault(row[0], row) != row:
                        raise ValueError(f"conflicting schedule entries {row[0]}")
        if games:
            db.executemany(
                "insert into core.schedule values (?,?,?,?,?,?,?,?)",
                list(games.values()),
            )
    elif provider == "final":
        observation = final_observation(json.loads(path.read_text()), scope, receipt)
        db.execute(
            "insert into core.completions values (?,?,?,?,?)",
            [scope, *observation, batch],
        )
    else:
        raise ValueError(f"unsupported input {batch}")
