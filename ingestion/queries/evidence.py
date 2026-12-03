"""Immutable filesystem evidence with bounded page reads and atomic directory promotion."""

import json
import tempfile
from pathlib import Path

from ..acquisition.sources import write_json
from ..database.snapshots import identifier

PAGE_SIZE = 256
SERIES = ("membership", "details", "comparison")


class FileEvidence:
    def __init__(self, root):
        self.root = Path(root)

    def save(self, result, membership, details, comparison, *, check=None):
        self.root.mkdir(parents=True, exist_ok=True)
        aid = identifier(result["analysis_id"])
        with tempfile.TemporaryDirectory(dir=self.root) as folder:
            target = Path(folder) / "complete"
            target.mkdir()
            counts = {}
            for key, rows in zip(
                SERIES, (membership, details, comparison), strict=True
            ):
                counts[key] = len(rows)
                for start in range(0, len(rows), PAGE_SIZE):
                    if check:
                        check()
                    (target / f"{key}-{start // PAGE_SIZE}.json").write_text(
                        json.dumps(
                            rows[start : start + PAGE_SIZE],
                            separators=(",", ":"),
                            allow_nan=False,
                        )
                    )
            write_json(target / "result.json", dict(result=result, counts=counts))
            if check:
                check()
            target.rename(self.root / aid)

    def read(self, aid, offset=0, limit=None, series=SERIES):
        folder = self.root / identifier(aid)
        if not folder.is_dir():
            # Previously saved single-file results remain accessible after migration.
            path = folder.with_suffix(".json")
            if not series and path.is_file():
                raise ValueError("rerun this legacy query to reuse its game sample")
            old = json.loads(path.read_text())
            counts = {k: len(old.get(k, [])) for k in SERIES}
            return dict(
                result=old["result"],
                counts=counts,
                **{
                    k: old.get(k, [])[offset : offset + limit if limit else None]
                    for k in series
                },
            )
        header = json.loads((folder / "result.json").read_text())
        for key in series:
            count = header["counts"][key]
            end = count if limit is None else min(count, offset + limit)
            pages = []
            for index in range(offset // PAGE_SIZE, (end + PAGE_SIZE - 1) // PAGE_SIZE):
                page = json.loads((folder / f"{key}-{index}.json").read_text())
                pages.extend(
                    page[max(0, offset - index * PAGE_SIZE) : end - index * PAGE_SIZE]
                )
            header[key] = pages
        return header
