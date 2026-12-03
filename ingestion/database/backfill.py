"""Checkpoint typed Retrosheet seasons, then reuse the verified partitions in native snapshot builds."""

import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path

import duckdb

from ..acquisition.sources import ROOT, sha, write_json
from . import ingest

VERSION = hashlib.sha256(
    "\n".join(
        (
            sha(Path(ingest.__file__)),
            sha(Path(__file__)),
            sha(Path(__file__).with_name("schema.sql")),
            duckdb.__version__,
        )
    ).encode()
).hexdigest()


def partition(root, receipt):
    return root / "partitions" / VERSION / receipt["key"] / receipt["sha256"]


def relations(receipt):
    facts = (
        ["tracking.pitches"]
        if receipt["key"].startswith("savant-")
        else [x[0] for x in ingest.RETRO.values()]
    )
    return facts + [
        "meta.dataset_scope",
        "meta.validation_results",
        "meta.import_batches",
    ]


def prepare(root, receipt):
    dest = partition(root, receipt)
    if (dest / "manifest.json").exists():
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        tmp = Path(tmp)
        output = tmp / "partition"
        output.mkdir()
        with duckdb.connect(str(tmp / "stage.db")) as db:
            db.execute("set threads=2")
            db.execute("set memory_limit='768MB'")
            db.execute((Path(__file__).parent / "schema.sql").read_text())
            ingest.import_file(db, root, receipt)
            files = {}
            for relation in relations(receipt):
                path = output / (relation + ".parquet")
                db.execute(
                    f"copy {relation} to ? (format parquet,compression zstd)",
                    [str(path)],
                )
                files[relation] = sha(path)
            write_json(output / "manifest.json", dict(normalizer=VERSION, files=files))
        try:
            os.rename(output, dest)
        except OSError:
            if not (dest / "manifest.json").exists():
                raise


def restore(db, root, receipt):
    dest = partition(root, receipt)
    manifest = dest / "manifest.json"
    if not manifest.exists():
        ingest.import_file(db, root, receipt)
        return
    checkpoint = json.loads(manifest.read_text())
    if checkpoint.get("normalizer") != VERSION:
        ingest.import_file(db, root, receipt)
        return
    files = checkpoint["files"]
    if set(files) != set(relations(receipt)):
        raise ValueError("incomplete or unexpected partition relations")
    for relation, digest in files.items():
        path = dest / (relation + ".parquet")
        if sha(path) != digest:
            raise ValueError("damaged partition")
    batch_path = dest / "meta.import_batches.parquet"
    staged = db.execute(
        "select batch,sha256 from read_parquet(?)", [str(batch_path)]
    ).fetchall()
    if staged != [(receipt["key"], receipt["sha256"])]:
        ingest.import_file(db, root, receipt)
        return
    db.execute(
        "insert into meta.import_batches values (?,?,?)",
        [receipt["key"], receipt["sha256"], json.dumps(receipt)],
    )
    for relation in sorted(files.keys() - {"meta.import_batches"}):
        path = dest / (relation + ".parquet")
        db.execute(
            f"create table if not exists {relation} as select * from read_parquet(?) limit 0",
            [str(path)],
        )
        db.execute(
            f"insert into {relation} by name select * from read_parquet(?)", [str(path)]
        )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--start", type=int, default=1800)
    p.add_argument("--end", type=int, default=2200)
    args = p.parse_args()
    failed = []
    for receipt_path in sorted(
        (ROOT / "batches").glob("retrosheet-[0-9]*.json"), reverse=True
    ):
        r = json.loads(receipt_path.read_text())
        if not args.start <= int(r["key"][-4:]) <= args.end:
            continue
        try:
            prepare(ROOT, r)
            print(r["key"], "normalized", flush=True)
        except (duckdb.Error, OSError, ValueError, KeyError) as exc:
            print(r["key"], str(exc)[:300], flush=True)
            write_json(
                ROOT / "rejected" / (r["key"] + ".json"),
                dict(batch=r["key"], sha256=r["sha256"], error=str(exc)),
            )
            failed.append(r["key"])
    raise SystemExit(bool(failed))


if __name__ == "__main__":
    main()
