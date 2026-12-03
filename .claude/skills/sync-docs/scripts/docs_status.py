"""Track which files in documentation/ the agent team has been synced with.

Standard library only. Run from anywhere inside the repository:

    python .claude/skills/sync-docs/scripts/docs_status.py            # show status
    python .claude/skills/sync-docs/scripts/docs_status.py record <file> --skills a,b --note "..."
    python .claude/skills/sync-docs/scripts/docs_status.py forget <file>

The manifest is documentation/.agent-sync.json. A document is "synced" when its
SHA-256 matches the one recorded there.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
DOCS = REPO / "documentation"
MANIFEST = DOCS / ".agent-sync.json"
# Files in the folder that describe the folder itself rather than the project.
SKIP = {"README.md", ".agent-sync.json", ".DS_Store"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load() -> dict:
    if not MANIFEST.exists():
        return {"documents": {}}
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def save(manifest: dict) -> None:
    manifest["documents"] = dict(sorted(manifest["documents"].items()))
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def current_files() -> dict[str, Path]:
    files = {}
    for path in sorted(DOCS.rglob("*")):
        if not path.is_file() or path.name in SKIP or path.name.startswith("~$"):
            continue
        files[path.relative_to(DOCS).as_posix()] = path
    return files


def key_for(argument: str) -> str:
    """Accept 'documentation/x.pdf', an absolute path, or 'x.pdf'."""
    path = Path(argument)
    if not path.is_absolute():
        candidate = (Path.cwd() / path).resolve()
        path = candidate if candidate.exists() else (DOCS / path).resolve()
    try:
        return path.resolve().relative_to(DOCS.resolve()).as_posix()
    except ValueError:
        sys.exit(f"Not inside {DOCS}: {argument}")


def status() -> int:
    recorded = load()["documents"]
    files = current_files()
    pending = 0
    for name, path in files.items():
        entry = recorded.get(name)
        if entry is None:
            print(f"NEW        {name}")
            pending += 1
        elif entry["sha256"] != sha256(path):
            print(f"CHANGED    {name}   (last synced {entry['synced']}; fed: {', '.join(entry['skills']) or 'nothing'})")
            pending += 1
        else:
            print(f"unchanged  {name}   (synced {entry['synced']}; fed: {', '.join(entry['skills']) or 'nothing'})")
    for name, entry in recorded.items():
        if name not in files:
            print(f"REMOVED    {name}   (was synced {entry['synced']}; fed: {', '.join(entry['skills']) or 'nothing'})")
            pending += 1
    print()
    print(f"{pending} document(s) need a sync." if pending else "Everything in documentation/ is synced.")
    return 0


def record(argument: str, skills: str, note: str) -> int:
    name = key_for(argument)
    path = DOCS / name
    if not path.is_file():
        sys.exit(f"No such document: {path}")
    manifest = load()
    manifest["documents"][name] = {
        "sha256": sha256(path),
        "synced": datetime.date.today().isoformat(),
        "skills": [s.strip() for s in skills.split(",") if s.strip()],
        "note": note,
    }
    save(manifest)
    print(f"Recorded {name}")
    return 0


def forget(argument: str) -> int:
    name = key_for(argument)
    manifest = load()
    if manifest["documents"].pop(name, None) is None:
        sys.exit(f"Not in the manifest: {name}")
    save(manifest)
    print(f"Forgot {name}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command")
    rec = commands.add_parser("record", help="mark a document as synced at its current contents")
    rec.add_argument("file")
    rec.add_argument("--skills", default="", help="comma-separated skills and agents this document fed")
    rec.add_argument("--note", default="", help="one line on what this version contributed")
    fgt = commands.add_parser("forget", help="drop a removed document from the manifest")
    fgt.add_argument("file")
    args = parser.parse_args()
    if args.command == "record":
        return record(args.file, args.skills, args.note)
    if args.command == "forget":
        return forget(args.file)
    return status()


if __name__ == "__main__":
    sys.exit(main())
