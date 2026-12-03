"""Restore a trusted operator manifest into the raw store, checking every pinned hash."""

import argparse
import json
from pathlib import Path

from .sources import ROOT, acquire, sha, write_json


def main():
    p = argparse.ArgumentParser()
    p.add_argument("manifest", type=Path)
    args = p.parse_args()
    missing = []
    for row in json.loads(args.manifest.read_text()):
        path = ROOT / row["file"]
        if not path.is_file() or sha(path) != row["sha256"]:
            received = acquire(
                ROOT,
                row["key"],
                row["url"],
                path.suffix[1:],
                refresh=True,
                expected_sha256=row["sha256"],
                promote=False,
            )
            if (
                "file" not in received
                or not path.is_file()
                or sha(path) != row["sha256"]
            ):
                missing.append(row["key"])
                continue
        write_json(ROOT / "batches" / (row["key"] + ".json"), row, if_absent=True)
    if missing:
        raise SystemExit(
            "Pinned bytes unavailable from current release for " + ", ".join(missing)
        )
    print("Verified all pinned inputs")


if __name__ == "__main__":
    main()
