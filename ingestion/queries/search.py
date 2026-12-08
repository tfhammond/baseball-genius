"""Partial, case- and accent-insensitive player and team name search for a search box.

Added beside `Service.resolve_subjects`, which keeps its exact-match behaviour
for its own callers. This reads only `core.people` and `core.team_seasons` in
the active snapshot, read-only, through the service's own connection, timeout
and unavailable reporting. The search text only ever reaches DuckDB as a bound
parameter; the column expressions below are fixed strings chosen in code.

All comparisons fold case and accents on both sides. A subject is returned
when the text appears anywhere in a player's full name ("first last") or in
one of a team's names, or equals a player's given name or a player or team ID.
Its rank is:

- exact (0): a player's first, last, full or given name, or ID, equals the
  text; a team's name in some season, or its ID, equals the text.
- word_start (1): a word of the player's full name, or of a team's name in
  some season, starts with the text ("rosa" in "De La Rosa").
- partial (2): the text is elsewhere inside the name.

A team is one row per teamID and franchID pair, since one teamID can belong
to two clubs (WAS). Which rows match decides only whether and how
the team ranks; its display name (the name in its latest season), `names`
(every name it had in the snapshot) and first and last season always come from
all of its rows, so they do not depend on the search text. Ties break on
display name, then ID, so the same text on the same snapshot always returns
the same rows in the same order.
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
        with q as (select {_fold("?")} as t, lower(?) as raw)
        select 'player' as kind, playerID as id,
          nullif(concat_ws(' ', nameFirst, nameLast), '') as name,
          {_year(columns, "debut")} as first_year,
          {_year(columns, "finalGame")} as last_year,
          case
            when {first} = t or {last} = t or {full} = t or {given} = t
              or lower(playerID) = raw then 0
            when starts_with({full}, t) or contains({full}, ' ' || t) then 1
            else 2
          end as match_rank
        from core.people, q
        where contains({full}, t) or {given} = t or lower(playerID) = raw
        order by match_rank, name nulls last, id
        limit ?
    """


def _teams(db):
    name = _fold("name")
    # A Lahman teamID can be reused by different clubs (WAS was the 1890s
    # Senators and is the Nationals), so a team is a teamID and franchID pair.
    # An older snapshot without franchID groups by teamID alone.
    franchise = "franchID" if "franchid" in column_names(db, "core.team_seasons") else "null"
    return f"""
        with q as (select {_fold("?")} as t, lower(?) as raw),
        seasons as (
          select yearID, teamID, cast({franchise} as varchar) as franchise_id, name
          from core.team_seasons
        ),
        hits as (
          select teamID, franchise_id, min(case
              when {name} = t or lower(teamID) = raw then 0
              when starts_with({name}, t) or contains({name}, ' ' || t) then 1
              else 2
            end) as match_rank
          from seasons, q
          where contains({name}, t) or lower(teamID) = raw
          group by teamID, franchise_id
        )
        select 'team' as kind, s.teamID as id, s.franchise_id,
          arg_max(s.name, s.yearID) filter (where s.name is not null) as name,
          array_sort(list(distinct s.name) filter (where s.name is not null)) as names,
          min(s.yearID) as first_year, max(s.yearID) as last_year,
          h.match_rank
        from hits h join seasons s
          on s.teamID = h.teamID and s.franchise_id is not distinct from h.franchise_id
        group by s.teamID, s.franchise_id, h.match_rank
        order by match_rank, name nulls last, id, franchise_id nulls last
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
        if not all(tables[k] in present for k in wanted):
            # A missing name table is not an empty result, and a search of both
            # kinds that could only cover one is not a complete one.
            return dict(
                delivery="completed",
                analysis="unavailable",
                reasons=["missing_dataset"],
            )
        rows, truncated = [], False
        for k in wanted:
            sql = _players(db) if k == "player" else _teams(db)
            cursor = db.execute(sql, [text, text, limit + 1])
            names = [d[0] for d in cursor.description]
            found = [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]
            truncated = truncated or len(found) > limit
            rows.extend(found[:limit])
        rows.sort(key=lambda r: (
            r["match_rank"], r["name"] is None, r["name"] or "", r["kind"], r["id"],
            r.get("franchise_id") or "",
        ))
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
                    franchise_id=row.get("franchise_id"),
                    name=row["name"],
                    names=list(names),
                    first_year=row["first_year"],
                    last_year=row["last_year"],
                    match=MATCH[row["match_rank"]],
                )
            )
        return dict(snapshot_id=version, truncated=truncated, matches=matches)
