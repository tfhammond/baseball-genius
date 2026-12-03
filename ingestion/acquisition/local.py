"""Register an operator-provided source extract under the same immutable batch contract."""

import argparse
import re
from pathlib import Path

from .sources import ROOT, acquire, write_json


def main():
    p = argparse.ArgumentParser()
    p.add_argument("file", type=Path)
    p.add_argument("--key", required=True)
    p.add_argument("--release", required=True)
    p.add_argument("--source", required=True, help="provider URL or source identifier")
    p.add_argument("--synthetic", action="store_true")
    args = p.parse_args()
    if not re.fullmatch(
        r"retrosheet-\d{4}|savant-\d{4}-\d\d-\d\d|lahman-(?:Batting|Pitching|Fielding|People|Teams)|schedule-\d{4}|(?:live|final)-\d+",
        args.key,
    ):
        p.error("unsupported provider or scope")
    path = args.file.resolve(strict=True)
    kind = path.suffix[1:].lower()
    if kind not in ("zip", "csv", "json"):
        p.error("expected a ZIP, CSV or JSON source")
    result = acquire(
        ROOT,
        args.key,
        path.as_uri(),
        kind,
        refresh=True,
        attributes=dict(
            acquisition_method="local_file",
            source_identifier=args.source,
            declared_release=args.release,
            synthetic=args.synthetic,
        ),
    )
    if "file" not in result:
        raise SystemExit(result.get("error", "local validation failed"))
    write_json(
        ROOT / "receipts" / args.key / (result["sha256"] + "-local.json"), result
    )
    print(result["sha256"])


if __name__ == "__main__":
    main()
