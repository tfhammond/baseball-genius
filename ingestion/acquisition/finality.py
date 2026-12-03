"""Resume small final-play receipts for a selected official-date interval."""

import argparse
import json
import time
from datetime import date

from .sources import ROOT, acquire, completed_regular_game


def main():
    p = argparse.ArgumentParser()
    p.add_argument("start", type=date.fromisoformat)
    p.add_argument("end", type=date.fromisoformat)
    p.add_argument(
        "--as-of",
        type=date.fromisoformat,
        help="request MLB's archived state at 23:59:59 UTC on this date",
    )
    args = p.parse_args()
    if args.start > args.end:
        p.error("start must be on or before end")
    games = set()
    for year in range(args.start.year, args.end.year + 1):
        receipt = json.loads((ROOT / "batches" / f"schedule-{year}.json").read_text())
        schedule = json.loads((ROOT / receipt["file"]).read_text())
        games.update(
            g["gamePk"]
            for day in schedule["dates"]
            for g in day["games"]
            if completed_regular_game(g)
            and args.start <= date.fromisoformat(g["officialDate"]) <= args.end
        )
    fields = "gamePk,gameData,datetime,officialDate,status,abstractGameState,detailedState,teams,away,home,teamCode,retrosheet,id,liveData,linescore,runs,plays,currentPlay,about,endTime,isComplete,metaData,timeStamp"
    failed = []
    for game in sorted(games):
        query = f"timecode={args.as_of:%Y%m%d}_235959&" if args.as_of else ""
        r = acquire(
            ROOT,
            f"final-{game}",
            f"https://statsapi.mlb.com/api/v1.1/game/{game}/feed/live?{query}fields={fields}",
            "json",
        )
        if "file" not in r:
            failed.append(game)
        time.sleep(0.15)
    print("requested", len(games), "failed", failed)
    raise SystemExit(bool(failed))


if __name__ == "__main__":
    main()
