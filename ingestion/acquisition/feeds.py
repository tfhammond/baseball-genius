"""Validate MLB payloads at acquisition and when reading older receipts."""

from datetime import date, datetime, timezone


def source_time(value):
    return datetime.strptime(value, "%Y%m%d_%H%M%S").replace(tzinfo=timezone.utc)


def _text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("missing text field")
    return value


def _id(value):
    if type(value) is not int or value <= 0:
        raise ValueError("invalid MLB identity")
    return value


def daily_games(feed, day):
    try:
        total = feed["totalGames"]
        if type(total) is not int or total < 0 or not isinstance(feed["dates"], list):
            raise ValueError("invalid schedule inventory")
        games = []
        ids = set()
        for bucket in feed["dates"]:
            if bucket["date"] != day or not isinstance(bucket["games"], list):
                raise ValueError("schedule date mismatch")
            if "totalGames" in bucket and bucket["totalGames"] != len(bucket["games"]):
                raise ValueError("inconsistent schedule date count")
            for g in bucket["games"]:
                pk = _id(g["gamePk"])
                if pk in ids or datetime.fromisoformat(g["gameDate"]).tzinfo is None:
                    raise ValueError("duplicate game or ambiguous start time")
                ids.add(pk)
                home, away = (
                    _id(g["teams"][s]["team"]["id"]) for s in ("home", "away")
                )
                if home == away:
                    raise ValueError("duplicate team")
                games.append(
                    dict(
                        game_pk=pk,
                        scheduled=g["gameDate"],
                        official_date=date.fromisoformat(g["officialDate"]).isoformat(),
                        status=_text(g["status"]["detailedState"]),
                        teams=g["teams"],
                    )
                )
        if len(games) != total:
            raise ValueError("inconsistent schedule game count")
        return games
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"invalid daily schedule for {day}: {exc}") from exc


def live_fields(game, pk):
    try:
        if _id(game["gamePk"]) != pk:
            raise ValueError("game identity mismatch")
        stamp = game["metaData"]["timeStamp"]
        source_time(stamp)
        status = game["gameData"]["status"]
        _text(status["abstractGameState"])
        _text(status["detailedState"])
        lines = game["liveData"]["linescore"]
        box = game["liveData"]["boxscore"]["teams"]
        team_ids = set()
        for side in ("home", "away"):
            if not isinstance(lines["teams"][side], dict) or not isinstance(
                box[side]["players"], dict
            ):
                raise ValueError("missing team line or player box")
            if _id(box[side]["team"]["id"]) != _id(
                game["gameData"]["teams"][side]["id"]
            ):
                raise ValueError("box score team identity mismatch")
            team_ids.add(box[side]["team"]["id"])
            if status["detailedState"] in (
                "In Progress",
                "Final",
                "Completed Early",
                "Game Over",
            ):
                runs = lines["teams"][side].get("runs")
                if type(runs) is not int or runs < 0:
                    raise ValueError("missing team score")
        if len(team_ids) != 2:
            raise ValueError("duplicate team")
        return dict(
            game_pk=pk,
            source_timestamp=stamp,
            game_state=status,
            linescore=lines,
            boxscore=box,
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"invalid live game {pk}: {exc}") from exc
