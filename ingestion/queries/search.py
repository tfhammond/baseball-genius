"""Partial, case-insensitive player and team name search for a search box.

Added beside `Service.resolve_subjects`, which keeps its exact-match behaviour
for its own callers. This reads only `core.people` and `core.team_seasons` in
the active snapshot, read-only, through the service's own connection, timeout
and unavailable reporting. The search text only ever reaches DuckDB as a bound
parameter; the column expressions below are fixed strings chosen in code.

Ranking: 0 exact (a player's full, last or given name or ID; a team's full
name or ID), 1 word_start (a player's full, first or last name starts with the
text; a team name or one of its words starts with it), 2 anywhere in the full
name. A team is one row per teamID with every name it carried in the snapshot. Ties
break on display name, then ID, so the same text on the same snapshot always
returns the same rows in the same order. Accents and case are ignored.
"""

from .coverage import column_names, relations

KINDS = ("player", "team")
MATCH = {0: "exact", 1: "word_start", 2: "partial"}
MAX_LIMIT = 100


def _fold(expr):
    return f"strip_accents(lower({expr}))"


def _year(columns, name):
    if name.lower() not in columns:
        return "null"
    return f"try_cast(left(cast({name} as varchar), 4) as integer)"


def _players(db):
    columns = column_names(db, "core.people")
    full = _fold("concat_ws(' ', nameFirst, nameLast)")
    first, last = _fold("nameFirst"), _fold("nameLast")
    given = _fold("nameGiven") if "namegiven" in columns else "null"
    return f"""
        select 'player' as kind, playerID as id,
          nullif(concat_ws(' ', nameFirst, nameLast), '') as name,
          {_year(columns, "debut")} as first_year,
          {_year(columns, "finalGame")} as last_year,
          case
            when {full} = t or lower(playerID) = lower(?) or {last} = t or {given} = t then 0
            when starts_with({full}, t) or starts_with({first}, t) or starts_with({last}, t) then 1
            else 2
          end as match_rank
        from core.people, (select {_fold("?")} as t)
        where contains({full}, t) or lower(playerID) = lower(?) or {given} = t
        order by match_rank, name nulls last, id
        limit ?
    """


def _teams():
    name = _fold("name")
    return f"""
        select 'team' as kind, teamID as id,
          arg_max(name, yearID) as name,
          array_sort(list(distinct name) filter (where name is not null)) as names,
          min(yearID) as first_year, max(yearID) as last_year,
          min(case
            when {name} = t or lower(teamID) = lower(?) then 0
            when starts_with({name}, t) then 1
            when contains({name}, ' ' || t) then 1
            else 2
          end) as match_rank
        from core.team_seasons, (select {_fold("?")} as t)
        where contains({name}, t) or lower(teamID) = lower(?)
        group by teamID
        order by match_rank, name nulls last, id
        limit ?
    """


def search_subjects(service, text, kind=None, limit=10, snapshot_id=None):
    """Return {snapshot_id, truncated, matches} or the service's unavailable dict."""
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 100:
        raise ValueError("expected search text of 1 to 100 characters")
    if kind is not None and kind not in KINDS:
        raise ValueError("expected kind player or team")
    if type(limit) is not int or not 1 <= limit <= MAX_LIMIT:
        raise ValueError(f"expected limit 1 to {MAX_LIMIT}")
    text = text.strip()
    return service._run(lambda: _search(service, text, kind, limit, snapshot_id), None)


def _search(service, text, kind, limit, snapshot_id):
    with service.connection(snapshot_id) as (version, db):
        present = relations(db)
        wanted = [k for k in KINDS if kind in (None, k)]
        tables = {"player": "core.people", "team": "core.team_seasons"}
        if not any(tables[k] in present for k in wanted):
            # Searching a snapshot without the name tables is not an empty result.
            return dict(
                delivery="completed",
                analysis="unavailable",
                reasons=["missing_dataset"],
            )
        rows, truncated = [], False
        for k in wanted:
            if tables[k] not in present:
                continue
            if k == "player":
                cursor = db.execute(_players(db), [text, text, text, limit + 1])
            else:
                cursor = db.execute(_teams(), [text, text, text, limit + 1])
            names = [d[0] for d in cursor.description]
            found = [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]
            truncated = truncated or len(found) > limit
            rows.extend(found[:limit])
        rows.sort(key=lambda r: (r["match_rank"], r["name"] is None, r["name"] or "", r["kind"], r["id"]))
        truncated = truncated or len(rows) > limit
        matches = []
        for row in rows[:limit]:
            names = row.get("names")
            if names is None:
                names = [row["name"]] if row["name"] else []
            matches.append(
                dict(
                    kind=row["kind"],
                    id=row["id"],
                    name=row["name"],
                    names=list(names),
                    first_year=row["first_year"],
                    last_year=row["last_year"],
                    match=MATCH[row["match_rank"]],
                )
            )
        return dict(snapshot_id=version, truncated=truncated, matches=matches)
