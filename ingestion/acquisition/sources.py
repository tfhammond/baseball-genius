"""Acquire immutable source files. Each successful receipt pins one complete response."""

import argparse
import hashlib
import json
import os
import re
import shutil
import tempfile
import time
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen

from config.environment import INGESTION_DATA

from .feeds import daily_games, live_fields, source_time
from .savant import daily_url

ROOT = INGESTION_DATA
RETRO = "https://www.retrosheet.org/downloads/"
LAHMAN = ("Batting", "Pitching", "Fielding", "Teams", "People")


def lahman_urls(table):
    return (
        f"https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/master/csv/Lahman/{table}.csv",
        f"https://vincentarelbundock.github.io/Rdatasets/csv/Lahman/{table}.csv",
    )


def completed_regular_game(game):
    return game.get("gameType") == "R" and game["status"]["detailedState"] in (
        "Final",
        "Completed Early",
    )


def final_play_end(feed, game_pk):
    status = feed.get("gameData", {}).get("status", {})
    play = feed.get("liveData", {}).get("plays", {}).get("currentPlay") or {}
    about = play.get("about") or {}
    if (
        str(feed.get("gamePk")) != game_pk
        or status.get("abstractGameState") != "Final"
        or status.get("detailedState", "Final") not in ("Final", "Completed Early")
        or about.get("isComplete") is not True
        or not isinstance(about.get("endTime"), str)
    ):
        raise ValueError(f"missing completed final play for game {game_pk}")
    end = about["endTime"]
    if datetime.fromisoformat(end).tzinfo is None:
        raise ValueError(f"final play for game {game_pk} lacks a time zone")
    return end


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def final_observation(feed, game_pk, receipt):
    end = final_play_end(feed, game_pk)
    url = urlsplit(receipt.get("url", ""))
    timecode = parse_qs(url.query).get("timecode", [])
    if (
        url.scheme == "https"
        and url.netloc == "statsapi.mlb.com"
        and url.path == f"/api/v1.1/game/{game_pk}/feed/live"
        and len(timecode) == 1
    ):
        bound = source_time(timecode[0])
        if (
            source_time(feed.get("metaData", {}).get("timeStamp", "")) > bound
            or datetime.fromisoformat(end) > bound
        ):
            raise ValueError("final feed lies outside its requested timecode")
        return end, bound, "mlb_timecode"
    return end, receipt.get("retrieved"), "receipt_observation"


def write_json(path, value, *, if_absent=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as out:
        json.dump(value, out, sort_keys=True, indent=2, allow_nan=False)
    if if_absent:
        try:
            os.link(out.name, path)
        except FileExistsError:
            pass
        finally:
            os.unlink(out.name)
    else:
        os.replace(out.name, path)


def validate_feed(key, payload, receipt):
    if key.startswith("live-"):
        live_fields(payload, int(key.removeprefix("live-")))
    elif key.startswith("current-schedule-"):
        if not daily_games(payload, key.removeprefix("current-schedule-")):
            return "confirmed_empty"
    elif key.startswith("final-"):
        final_observation(payload, key.removeprefix("final-"), receipt)
    return "rows_downloaded"


def acquire(
    root,
    key,
    url,
    kind,
    refresh=False,
    *,
    expected_sha256=None,
    promote=True,
    attributes=None,
):
    receipt = root / "batches" / (key + ".json")
    if receipt.exists() and not refresh:
        old = json.loads(receipt.read_text())
        if (
            old.get("url") == url
            and old["status"] in ("rows_downloaded", "confirmed_empty")
            and (expected_sha256 is None or old["sha256"] == expected_sha256)
            and (root / old["file"]).is_file()
            and sha(root / old["file"]) == old["sha256"]
        ):
            if not key.startswith(("final-", "live-", "current-schedule-")):
                return old
            try:
                validate_feed(key, json.loads((root / old["file"]).read_text()), old)
            except (TypeError, ValueError):
                pass  # Retry a receipt accepted before payload validation.
            else:
                return old
    raw = root / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    use_pybaseballstats = key.startswith("savant-") and url.startswith(
        "https://baseballsavant.mlb.com/"
    )
    # The pinned package handles Statcast retries and response validation internally.
    attempts = 1 if use_pybaseballstats else 3
    for attempt in range(attempts):
        with tempfile.NamedTemporaryFile(dir=raw, delete=False) as stream:
            tmp = Path(stream.name)
        record = dict(
            key=key,
            url=url,
            retrieved=datetime.now(timezone.utc).isoformat(),
            adapter=1,
        )
        record.update(attributes or {})
        try:
            if use_pybaseballstats:
                from .savant import download_csv

                record["package_version"] = download_csv(url, tmp)
                record["acquisition_method"] = "pybaseballstats"
                record["package_source"] = "PyPI"
            else:
                with (
                    urlopen(
                        Request(
                            url,
                            headers={"User-Agent": "BatLab ingestion/1"},
                        ),
                        timeout=60,
                    ) as res,
                    tmp.open("wb") as out,
                ):
                    shutil.copyfileobj(res, out)
                    out.flush()
                    size = res.headers.get("Content-Length")
                    if size and tmp.stat().st_size != int(size):
                        raise OSError("truncated response")
            status = "rows_downloaded"
            if kind == "zip":
                with zipfile.ZipFile(tmp) as z:
                    if not z.namelist() or z.testzip():
                        raise ValueError("invalid archive")
            elif kind == "json":
                response = json.loads(tmp.read_bytes())
                status = validate_feed(key, response, record)
            elif kind == "csv":
                with tmp.open(encoding="utf-8-sig") as inp:
                    header = inp.readline()
                    if "," not in header or not inp.readline().strip():
                        raise ValueError("empty or unrecognized CSV")
            digest = sha(tmp)
            if expected_sha256 is not None and digest != expected_sha256:
                raise ValueError(f"checksum mismatch for pinned batch {key}")
            path = raw / (digest + "." + kind)
            record.update(
                status=status,
                sha256=digest,
                bytes=tmp.stat().st_size,
                file=str(path.relative_to(root)),
            )
            os.replace(tmp, path)
            provider, _, scope = key.partition("-")
            origins = {
                "retrosheet": "Retrosheet",
                "raw": "Retrosheet",
                "lahman": "Lahman via Rdatasets",
                "schedule": "MLB Stats API",
                "current": "MLB Stats API",
                "live": "MLB Stats API",
                "final": "MLB Stats API",
                "savant": "Baseball Savant",
            }
            record.update(
                provider=origins.get(provider, provider),
                requested_scope=scope,
                release_id=digest,
                format=kind,
            )
            pinned = root / "receipts" / key / (digest + ".json")
            if not pinned.exists():
                write_json(pinned, record)
            if promote:
                write_json(receipt, record)
            return record
        except (OSError, RuntimeError, ValueError, zipfile.BadZipFile) as exc:
            status = (
                "schema_rejection"
                if isinstance(exc, (ValueError, zipfile.BadZipFile))
                else "transient_failure"
            )
            if isinstance(exc, HTTPError) and exc.code in (401, 403, 404):
                status = "unavailable_scope"
            record.update(status=status, error=str(exc))
            write_json(root / "failures" / (key + ".json"), record)
            if status != "transient_failure" or attempt == attempts - 1:
                return record
            time.sleep(2**attempt)
        finally:
            tmp.unlink(missing_ok=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--retro", nargs="+", type=int)
    p.add_argument("--all-retro", action="store_true")
    p.add_argument("--register", action="store_true")
    p.add_argument("--lahman", action="store_true")
    p.add_argument("--day", type=date.fromisoformat)
    p.add_argument("--schedule-day", type=date.fromisoformat)
    p.add_argument("--tracking-season", type=int)
    p.add_argument("--through", type=date.fromisoformat)
    p.add_argument("--events", type=int, nargs="+")
    p.add_argument("--schedule", type=int, nargs="+")
    p.add_argument("--live", type=int)
    p.add_argument("--refresh", action="store_true")
    args = p.parse_args()
    jobs = []
    if args.all_retro:
        inventory = acquire(
            ROOT,
            "retrosheet-inventory",
            RETRO + "csvdownloads.html",
            "html",
            args.refresh,
        )
        page = (ROOT / inventory["file"]).read_text()
        years = sorted(
            set(int(y) for y in re.findall(r"/(\d{4})/\1csvs\.zip", page)), reverse=True
        )
        if not years:
            raise ValueError("inventory format changed")
    else:
        years = args.retro or []
    for y in years:
        jobs.append((f"retrosheet-{y}", f"{RETRO}{y}/{y}csvs.zip", "zip"))
    if args.register:
        release = acquire(
            ROOT,
            "chadwick-release",
            "https://api.github.com/repos/chadwickbureau/register/commits/master",
            "json",
            args.refresh,
        )
        if "file" not in release:
            raise SystemExit(release["error"])
        commit = json.loads((ROOT / release["file"]).read_text())["sha"]
        for suffix in "0123456789abcdef":
            jobs.append(
                (
                    f"register-{suffix}",
                    f"https://raw.githubusercontent.com/chadwickbureau/register/{commit}/data/people-{suffix}.csv",
                    "csv",
                )
            )
    if args.lahman:
        for name in LAHMAN:
            jobs.append(
                (
                    f"lahman-{name}",
                    lahman_urls(name)[0],
                    "csv",
                )
            )
    for year in args.events or []:
        jobs.append(
            (
                f"raw-events-{year}",
                f"https://www.retrosheet.org/events/{year}eve.zip",
                "zip",
            )
        )
    if args.through and (not args.day or args.through < args.day):
        p.error("--through requires an ordered date range")
    for offset in range(
        ((args.through or args.day) - args.day).days + 1 if args.day else 0
    ):
        d = (args.day + timedelta(days=offset)).isoformat()
        jobs.append(
            (
                "savant-" + d,
                daily_url(d),
                "csv",
            )
        )
    if args.schedule_day:
        d = args.schedule_day.isoformat()
        jobs.append(
            (
                "current-schedule-" + d,
                "https://statsapi.mlb.com/api/v1/schedule?sportId=1&date=" + d,
                "json",
            )
        )
    if args.tracking_season:
        key = f"schedule-{args.tracking_season}"
        schedule = acquire(
            ROOT,
            key,
            f"https://statsapi.mlb.com/api/v1/schedule?sportId=1&season={args.tracking_season}&gameTypes=R",
            "json",
            refresh=args.refresh,
        )
        if "file" not in schedule:
            raise SystemExit(schedule.get("error", "schedule unavailable"))
        dates = sorted(
            {
                g["officialDate"]
                for d in json.loads((ROOT / schedule["file"]).read_text())["dates"]
                for g in d["games"]
                if completed_regular_game(g)
            }
        )
        for d in dates:
            jobs.append(
                (
                    "savant-" + d,
                    daily_url(d),
                    "csv",
                )
            )
    for year in args.schedule or []:
        jobs.append(
            (
                f"schedule-{year}",
                f"https://statsapi.mlb.com/api/v1/schedule?sportId=1&season={year}&gameTypes=R",
                "json",
            )
        )
    if args.live:
        jobs.append(
            (
                f"live-{args.live}",
                f"https://statsapi.mlb.com/api/v1.1/game/{args.live}/feed/live",
                "json",
            )
        )
    ok = True
    for job in jobs:
        result = acquire(ROOT, *job, refresh=args.refresh)
        print(job[0], result["status"], result.get("error", ""), flush=True)
        ok &= "file" in result
        time.sleep(0.5)
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
