"""Replay two real box/event ledgers and simulate removal and a damaged candidate in isolation."""

import csv
import io
import json
import tempfile
import zipfile
from pathlib import Path

from .benchmark import DOCS
from ..database.ingest import RETRO
from ..database.snapshots import ROOT, active, build, open_version, path_for, publish
from ..acquisition.sources import sha, write_json


def main():
    batch = json.loads((ROOT / "batches/retrosheet-2025.json").read_text())
    target = "CHN202503180"
    other = "CHN202503190"
    with (
        tempfile.TemporaryDirectory() as tmp,
        zipfile.ZipFile(ROOT / batch["file"]) as source,
    ):
        root = Path(tmp)
        full, corrected = root / "original.zip", root / "revised.zip"
        with (
            zipfile.ZipFile(full, "w", zipfile.ZIP_DEFLATED) as first,
            zipfile.ZipFile(corrected, "w", zipfile.ZIP_DEFLATED) as second,
        ):
            for dataset in RETRO:
                name = f"2025{dataset}.csv"
                inp = csv.DictReader(
                    io.TextIOWrapper(source.open(name), encoding="utf-8-sig")
                )
                buffers = [io.StringIO(), io.StringIO()]
                writers = [csv.DictWriter(b, inp.fieldnames) for b in buffers]
                for writer in writers:
                    writer.writeheader()
                for row in inp:
                    if (
                        row.get("gid") in (target, other)
                        or dataset == "allplayers"
                        and row["team"] in ("LAN", "CHN")
                    ):
                        writers[0].writerow(row)
                        if row.get("gid") != other:
                            writers[1].writerow(row)
                first.writestr(name, buffers[0].getvalue())
                second.writestr(name, buffers[1].getvalue())

        def candidate(path):
            return build(
                root,
                [
                    dict(
                        key="retrosheet-2025",
                        file=path.name,
                        sha256=sha(path),
                        scope="isolated replay fixture",
                    )
                ],
            )

        def facts(version):
            _, db = open_version(root, version)
            with db:
                return {
                    table: db.execute(
                        f"select gid,count(*) from {table} group by gid order by gid"
                    ).fetchall()
                    for table, _ in RETRO.values()
                    if table != "core.rosters"
                }

        original = candidate(full)
        publish(root, original)
        observed = facts(original)
        replay = candidate(full)
        publish(root, replay)
        assert facts(replay) == observed
        updated = candidate(corrected)
        publish(root, updated)
        revised = facts(updated)
        for table in observed:
            assert revised[table] == [
                (gid, n) for gid, n in observed[table] if gid == target
            ]
        damaged = candidate(full)
        with path_for(root, damaged).open("ab") as out:
            out.write(b"intentional isolated integrity failure")
        try:
            publish(root, damaged)
        except ValueError as exc:
            failure = str(exc)
        else:
            raise AssertionError("damaged candidate published")
        assert active(root)[1] == updated
        publish(root, original, rollback=True)
        assert facts(original) == observed
        write_json(
            DOCS / "reports" / "replay-results.json",
            dict(
                real_release=batch["sha256"],
                original=observed,
                replayed=True,
                simulated_removal=other,
                replacement=revised,
                rejected=failure,
                active_preserved=True,
                rollback=True,
            ),
        )
        print(
            "Replayed real extracts, removed obsolete children, rejected damaged file and rolled back"
        )


if __name__ == "__main__":
    main()
