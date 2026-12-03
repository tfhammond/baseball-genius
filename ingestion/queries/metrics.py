"""Version 1 definitions. Rates pool integer components and retain both OPS denominators."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Metric:
    fields: tuple
    unit: str
    calculate: object


def count(name):
    return Metric((name,), "count", lambda x: (x[name], []))


def ratio(fields, numerator, denominator, unit="ratio"):
    def calculate(x):
        d = denominator(x)
        return (numerator(x) / d if d else None, [d])

    return Metric(tuple(fields.split()), unit, calculate)


def tb(x):
    return x["h"] + x["doubles"] + 2 * x["triples"] + 3 * x["hr"]


def ob_num(x):
    return x["h"] + x["bb"] + x["hbp"]


def ob_den(x):
    return x["ab"] + x["bb"] + x["hbp"] + x["sf"]


def ops(x):
    d = ob_den(x)
    return (ob_num(x) / d + tb(x) / x["ab"] if d and x["ab"] else None, [d, x["ab"]])


BATTING = {
    k: count(k)
    for k in "pa ab h doubles triples hr bb hbp so sf sh r rbi sb cs".split()
}
bases = ("h", "doubles", "triples", "hr")
BATTING.update(
    singles=Metric(
        bases, "count", lambda x: (x["h"] - x["doubles"] - x["triples"] - x["hr"], [])
    ),
    tb=Metric(bases, "count", lambda x: (tb(x), [])),
    ba=ratio("h ab", lambda x: x["h"], lambda x: x["ab"]),
    obp=ratio("h bb hbp ab sf", ob_num, ob_den),
    slg=ratio("h doubles triples hr ab", tb, lambda x: x["ab"]),
    iso=ratio("h doubles triples hr ab", lambda x: tb(x) - x["h"], lambda x: x["ab"]),
    ops=Metric(bases + ("ab", "bb", "hbp", "sf"), "ratio", ops),
)
PITCHING = {k: count(k) for k in "g gs outs er r h bb so hr bf".split()}
PITCHING.update(
    era=ratio("outs er", lambda x: 27 * x["er"], lambda x: x["outs"], "runs_per_9"),
    whip=ratio(
        "bb h outs", lambda x: 3 * (x["bb"] + x["h"]), lambda x: x["outs"], "per_inning"
    ),
    k9=ratio("so outs", lambda x: 27 * x["so"], lambda x: x["outs"], "per_9"),
    k_pct=ratio("so bf", lambda x: x["so"], lambda x: x["bf"]),
    bb_pct=ratio("bb bf", lambda x: x["bb"], lambda x: x["bf"]),
)
TEAM = {k: count(k) for k in "games wins losses ties runs_for runs_against".split()}
TEAM["differential"] = Metric(
    ("runs_for", "runs_against"),
    "runs",
    lambda x: (x["runs_for"] - x["runs_against"], []),
)
TRACKING = {
    k: count(k)
    for k in (
        "physical_pitches",
        "automatic_actions",
        "velocity_known",
        "swings",
        "misses",
    )
}
TRACKING["velocity_mph"] = ratio(
    "velocity_sum velocity_known",
    lambda x: x["velocity_sum"],
    lambda x: x["velocity_known"],
    "mph",
)
TRACKING["whiff_rate"] = ratio(
    "misses swings", lambda x: x["misses"], lambda x: x["swings"]
)
CATALOG = {"batting": BATTING, "pitching": PITCHING, "team": TEAM, "tracking": TRACKING}
BAT = dict(
    zip(
        "ab h doubles triples hr bb hbp so sf sh r rbi sb cs".split(),
        "AB H X2B X3B HR BB HBP SO SF SH R RBI SB CS".split(),
        strict=True,
    )
)
PIT = dict(
    zip(
        "g gs outs er r h bb so hr bf".split(),
        "G GS IPouts ER R H BB SO HR BFP".split(),
        strict=True,
    )
)
TEAM_SEASON = dict(games="G", wins="W", losses="L", runs_for="R", runs_against="RA")
BOX = {
    **{
        k: "b_" + v
        for k, v in zip(
            BAT, "ab h d t hr w hbp k sf sh r rbi sb cs".split(), strict=True
        )
    },
    "pa": "b_pa",
}
EVENT = dict(
    pa="pa",
    ab="ab",
    h="single+double+triple+hr",
    doubles="double",
    triples="triple",
    hr="hr",
    bb="walk",
    hbp="hbp",
    so="k",
    sf="sf",
    sh="sh",
    rbi="rbi",
)
PITCH_BOX = dict(
    g="1",
    gs="case when p_seq>1 and p_gs is null then 0 else p_gs end",
    outs="p_ipouts",
    er="p_er",
    r="p_r",
    h="p_h",
    bb="p_w",
    so="p_k",
    hr="p_hr",
    bf="p_bfp",
)

TEAM_BOX = dict(
    games="1", wins="win", losses="loss", ties="tie", runs_for="b_r", runs_against="p_r"
)
SEASON_TEAM_MAPPINGS = {
    "team": TEAM_SEASON,
    "batting": {k: v for k, v in BAT.items() if k not in ("sh", "rbi")},
    "pitching": dict(
        outs="IPouts", er="ER", r="RA", h="HA", bb="BBA", so="SOA", hr="HRA"
    ),
}
METHOD_MAPPINGS = {
    "batting": {
        "batting_season_stints": BAT,
        "team_game": BOX,
        "batting_game": BOX,
        "batting_events": EVENT,
    },
    "pitching": {
        "pitching_season_stints": PIT,
        "team_game": {k: v for k, v in PITCH_BOX.items() if k not in ("g", "gs")},
        "pitching_game": PITCH_BOX,
    },
    "team": {"team_game": TEAM_BOX},
}
for _domain, _mapping in SEASON_TEAM_MAPPINGS.items():
    METHOD_MAPPINGS[_domain]["team_season_totals"] = _mapping


def reduce_cells(rows, catalog, metrics, supported, unresolved=0, *, observed=False):
    result = {}
    for name in metrics:
        metric = catalog[name]
        components = {}
        missing = {}
        for k in metric.fields:
            values = [row.get(k) for row in rows]
            missing[k] = (
                None if unresolved or k not in supported else values.count(None)
            )
            components[k] = sum(values) if missing[k] == 0 else None
        value, denominators = None, []
        if not set(metric.fields) <= set(supported):
            status = "unsupported"
        elif unresolved or any(missing.values()):
            status = "incomplete"
        else:
            value, denominators = metric.calculate(components)
            status = "undefined" if value is None else "valid"
        result[name] = dict(
            status=status,
            value=value,
            unit=metric.unit,
            components=components,
            denominators=denominators,
            missing=missing,
        )
        if observed and status == "incomplete":
            eligible = [
                row
                for row in rows
                if all(row.get(k) is not None for k in metric.fields)
            ]
            pooled = {
                k: sum(row[k] for row in eligible) if eligible else None
                for k in metric.fields
            }
            observed_value, denominators = (
                metric.calculate(pooled) if eligible else (None, [])
            )
            result[name]["observed"] = dict(
                value=observed_value,
                components=pooled,
                denominators=denominators,
                contributing_rows=len(eligible),
                available_rows=len(rows),
            )
    return result
