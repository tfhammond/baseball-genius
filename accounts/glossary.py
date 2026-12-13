"""Plain-language definitions for the first BatLab glossary terms."""

GLOSSARY_TERMS = (
    {
        "abbreviation": "AVG",
        "name": "Batting average",
        "metric": "ba",
        "definition": "How often a batter gets a hit in an at-bat.",
    },
    {
        "abbreviation": "OBP",
        "name": "On-base percentage",
        "metric": "obp",
        "definition": (
            "How often a batter reaches base by a hit, walk, or hit by pitch, "
            "out of at-bats, walks, times hit by a pitch and sacrifice flies."
        ),
    },
    {
        "abbreviation": "SLG",
        "name": "Slugging percentage",
        "metric": "slg",
        "definition": (
            "The average number of bases a batter earns per at-bat. Extra-base "
            "hits count for more bases than singles."
        ),
    },
    {
        "abbreviation": "ERA",
        "name": "Earned run average",
        "metric": "era",
        "definition": (
            "How many earned runs a pitcher allows for every nine innings pitched."
        ),
    },
)
