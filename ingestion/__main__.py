"""Run with uv run --locked python -m ingestion."""

import argparse
import json
import sys
from pathlib import Path

import duckdb

from .queries.service import Service
from .database.snapshots import (
    ROOT,
    active,
    adopt,
    build,
    control,
    inputs,
    normalized_years,
    open_version,
    path_for,
    publish,
    retire,
)
from .acquisition.sources import sha, write_json


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="op", required=True)
    for name in ("doctor", "sources", "coverage", "validate"):
        sub.add_parser(name)
    b = sub.add_parser("build")
    b.add_argument("--retro", nargs="+", type=int, default=[])
    b.add_argument("--all-normalized", action="store_true")
    b.add_argument("--manifest", type=Path)
    b.add_argument("--save-manifest", type=Path)
    a = sub.add_parser("adopt", help="verify and activate a distributed DuckDB snapshot")
    a.add_argument("id")
    a.add_argument("--sha256", required=True)
    a.add_argument("--file", type=Path, help="source file, defaults to snapshots/<id>.duckdb")
    for name in ("query", "research"):
        sub.add_parser(name).add_argument("request", type=Path)
    for name in ("publish", "rollback", "retire", "evidence"):
        sub.add_parser(name).add_argument("id")
    sub.add_parser("live").add_argument("game_pk", type=int)
    sub.add_parser("resolve").add_argument("name")
    args = p.parse_args()
    s = Service()
    if args.op == "build":
        receipts = (
            json.loads(args.manifest.read_text())
            if args.manifest
            else inputs(
                ROOT, normalized_years(ROOT) if args.all_normalized else args.retro
            )
        )
        if args.save_manifest:
            write_json(args.save_manifest, receipts)
        result = build(ROOT, receipts)
    elif args.op == "adopt":
        adopt(ROOT, args.id, args.sha256, args.file)
        result = active()
    elif args.op == "retire":
        retire(ROOT, args.id)
        result = dict(retired=args.id)
    elif args.op in ("publish", "rollback"):
        publish(ROOT, args.id, args.op == "rollback")
        result = active()
    elif args.op == "doctor":
        result = dict(
            root=str(ROOT.resolve()), duckdb=duckdb.__version__, active=active()
        )
    elif args.op == "sources":
        result = {
            key: [
                json.loads(f.read_text()) for f in sorted((ROOT / key).glob("*.json"))
            ]
            for key in ("batches", "failures")
        }
    elif args.op == "coverage":
        result = s.describe_capabilities()
    elif args.op == "validate":
        version, db = open_version(ROOT)
        with db, control(ROOT) as catalog:
            checksum = catalog.execute(
                "select checksum from versions where id=?", (version,)
            ).fetchone()[0]
            if sha(path_for(ROOT, version)) != checksum:
                raise ValueError("snapshot checksum mismatch")
            result = dict(
                snapshot_id=version,
                verified_sha256=checksum,
                checks=db.execute(
                    "from meta.validation_results order by all"
                ).fetchall(),
            )
    elif args.op == "resolve":
        result = s.resolve_subjects(args.name)
    elif args.op == "live":
        result = s.get_live_game(args.game_pk)
    elif args.op == "evidence":
        result = s.get_analysis_evidence(args.id)
    else:
        request = json.loads(args.request.read_text())
        result = (
            s.query_stats(request) if args.op == "query" else s.analyze_events(request)
        )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, duckdb.Error) as exc:
        sys.exit(str(exc))
