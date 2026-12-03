"""Build a validated snapshot with replacement tracking and schedule inputs."""

import json
from pathlib import Path

import duckdb

from ..acquisition.sources import write_json
from .snapshots import ROOT, active, build, open_version, path_for, pin


def refresh(root, receipts):
    prefixes = ("savant-", "schedule-", "register-")
    if any(not row["key"].startswith(prefixes) for row in receipts):
        raise ValueError(
            "refresh accepts only tracking, schedule and register receipts"
        )
    replaced = (
        prefixes
        if any(row["key"].startswith("register-") for row in receipts)
        else prefixes[:2]
    )
    generation, base = active(root)
    with pin(root, base):
        _, db = open_version(root, base)
        with db:
            retained = [
                json.loads(manifest)
                for key, manifest in db.execute(
                    "select batch,manifest from meta.import_batches"
                ).fetchall()
                if not key.startswith(replaced)
            ]
    return build(root, retained + list(receipts), base_generation=generation)


def main():
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--save-manifest", type=Path)
    p.add_argument("--inputs", type=Path)
    args = p.parse_args()
    receipts = [
        json.loads(f.read_text())
        for f in sorted((ROOT / "batches").glob("*.json"))
        if f.stem.startswith(("schedule-", "savant-"))
    ]
    if args.inputs:
        receipts = json.loads(args.inputs.read_text())
    version = refresh(ROOT, receipts)
    if args.save_manifest:
        with duckdb.connect(str(path_for(ROOT, version)), read_only=True) as db:
            write_json(
                args.save_manifest,
                [
                    json.loads(r[0])
                    for r in db.execute(
                        "select manifest from meta.import_batches order by batch"
                    ).fetchall()
                ],
            )
    print(version)


if __name__ == "__main__":
    main()
