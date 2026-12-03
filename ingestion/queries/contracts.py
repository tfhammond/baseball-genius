"""JSON Schemas for backend and model tool clients. Service checks enforce grain and coverage."""

from .metrics import CATALOG


def closed(properties, required=()):
    return dict(
        type="object",
        properties=properties,
        required=list(required),
        additionalProperties=False,
    )


def choice(*values):
    return {"enum": list(values)}


STRING = dict(type="string", minLength=1, maxLength=100)
ID = dict(type="string", pattern="^[0-9a-f]{32}$")
YEAR = dict(type="integer", minimum=1800, maximum=2200)
DATE = dict(type="string", format="date")
METRICS = dict(
    type="array",
    items=choice(*sorted(set().union(*CATALOG.values()))),
    minItems=1,
    maxItems=32,
)
SUBJECT = closed(
    dict(type=choice("team", "player", "league"), id=STRING), ("type", "id")
)
LOCATION = closed(dict(location=choice("home", "away")))
SEASON = closed(
    dict(type=choice("season_range"), start=YEAR, end=YEAR), ("type", "start", "end")
)
DATES = closed(
    dict(type=choice("date_range"), season=YEAR, start=DATE, end=DATE),
    ("type", "season", "start", "end"),
)
LAST = closed(
    dict(
        type=choice(
            "last_n_team_games", "last_n_player_games", "last_n_pitcher_starts"
        ),
        n=dict(type="integer", minimum=1, maximum=200),
        season=YEAR,
        as_of=DATE,
        role=choice("any", "batting", "pitching", "catching"),
        cutoff_mode=choice("completed_games_by_end_of_date"),
    ),
    ("type", "n", "season", "as_of", "cutoff_mode"),
)
BENCH = closed(
    dict(
        league_id=choice("AL", "NL"),
        exclude_subject=dict(type="boolean"),
        window_mode=choice("anchor_subject_same_dates"),
    ),
    ("league_id", "exclude_subject", "window_mode"),
)
QUERY = closed(
    dict(
        contract_version=choice("1"),
        snapshot_id=ID,
        sample_ref=ID,
        domain=choice(*CATALOG),
        metrics=METRICS,
        subjects=dict(type="array", minItems=1, maxItems=8, items=SUBJECT),
        window=dict(oneOf=[SEASON, DATES, LAST]),
        competition_scope=STRING,
        coverage_policy=choice("strict", "observed"),
        event_filters=closed(dict(pitcher_hand=choice("L", "R"), pitch_type=STRING)),
        game_filters=LOCATION,
        within_window_game_filters=LOCATION,
        game_types=choice(["regular"]),
        benchmark=dict(
            oneOf=[
                BENCH,
                closed(
                    dict(window_mode=choice("each_subject_last_n")), ("window_mode",)
                ),
            ]
        ),
        group_by=choice(
            [], ["team"], ["player"], ["team", "season"], ["player", "season"]
        ),
        qualification=closed(
            dict(metric=STRING, minimum=dict(type="integer", minimum=0)),
            ("metric", "minimum"),
        ),
        sort=closed(
            dict(metric=STRING, direction=choice("asc", "desc")),
            ("metric", "direction"),
        ),
        limit=dict(type="integer", minimum=1, maximum=1000),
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
RESEARCH = closed(
    dict(
        contract_version=choice("1"),
        snapshot_id=ID,
        sample_ref=ID,
        games=dict(
            type="array",
            maxItems=500,
            items=dict(type="array", minItems=2, maxItems=2, items=STRING),
        ),
        template=choice("contains_pitch", "ends_with_pitch", "runs_after_leadoff_walk"),
        metrics=METRICS,
        pitch_type=STRING,
        include_intentional=dict(type="boolean"),
    ),
    ("contract_version", "template"),
)
RESULT = dict(
    type="object",
    required=["delivery", "analysis"],
    properties=dict(
        delivery=choice("completed", "timed_out", "cancelled", "failed"),
        analysis=choice("complete", "partial", "invalid", "unavailable"),
        snapshot_id=ID,
        analysis_id=ID,
        data_kind=choice("historical", "synthetic", "mixed", "unknown"),
        reasons=dict(type="array", items=STRING),
        sample=dict(
            type="object", required=["state", "grain", "count", "digest", "sample_ref"]
        ),
        rows=dict(type="array", items=dict(type="object", required=["cells"])),
    ),
)
