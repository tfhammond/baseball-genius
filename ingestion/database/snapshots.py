"""Local immutable artifacts with a transactional SQLite publication pointer."""

import json
import os
import re
import shutil
import sqlite3
import tempfile
import uuid
from contextlib import closing, contextmanager
from pathlib import Path

import duckdb

from ..acquisition.sources import ROOT, sha
from .backfill import partition, restore
from .checks import validate
from .ingest import import_file

PACKAGE = Path(__file__).parent
SCHEMA_VERSION = 3
READ_CONFIG = {"threads": 1, "memory_limit": "256MB"}


class SnapshotUnavailable(ValueError):
    """The requested published data is unavailable in the local catalog."""


@contextmanager
def control(root):
    root.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(root / "catalog.sqlite3", timeout=30)) as db:
        with db:
            db.execute(
                "create table if not exists versions(id text primary key, base integer, checksum text, published integer)"
            )
            db.execute(
                "create table if not exists active(singleton integer primary key check(singleton=1), generation integer, id text)"
            )
            db.execute("insert or ignore into active values(1,0,null)")
            db.execute(
                "create table if not exists leases(token text primary key, id text not null)"
            )
            db.execute(
                "create table if not exists history(generation integer primary key, id text)"
            )
        with db:
            yield db


def active(root=ROOT):
    with control(root) as db:
        return db.execute("select generation,id from active").fetchone()


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{32}", value):
        raise ValueError("invalid artifact ID")
    return value


def path_for(root, version):
    return root / "snapshots" / (identifier(version) + ".duckdb")


def build(root, receipts, *, base_generation=None):
    generation = active(root)[0] if base_generation is None else base_generation
    version = uuid.uuid4().hex
    path = path_for(root, version)
    path.parent.mkdir(exist_ok=True)
    try:
        with duckdb.connect(str(path)) as db:
            db.execute("set threads=2")
            db.execute("set memory_limit='1GB'")
            db.execute("begin transaction")
            db.execute((PACKAGE / "schema.sql").read_text())
            for r in sorted(receipts, key=lambda x: x["key"]):
                if r["key"].startswith(("retrosheet-", "savant-")):
                    restore(db, root, r)
                    # A candidate is private until publication. Commit each season to bound WAL/memory.
                    db.execute("commit")
                    db.execute("begin transaction")
                else:
                    import_file(db, root, r)
            for statement in (PACKAGE / "views.sql").read_text().split(";"):
                if statement.strip():
                    try:
                        db.execute(statement)
                    except duckdb.CatalogException as exc:
                        if "does not exist" not in str(exc):
                            raise
                        # A provider can be absent. Never suppress missing columns or invalid SQL.
            if not db.execute("select count(*) from meta.dataset_scope").fetchone()[0]:
                raise ValueError("candidate has no typed facts")
            validate(db)
            db.execute(
                "create table meta.snapshot as select ? as id,? as schema_version,1 as catalog_version,? as duckdb_version",
                [version, SCHEMA_VERSION, duckdb.__version__],
            )
            dependencies = [(p.name, sha(p)) for p in sorted(PACKAGE.glob("*.sql"))]
            dependencies += [
                (path.name, sha(path))
                for path in (
                    PACKAGE / "ingest.py",
                    PACKAGE / "backfill.py",
                    PACKAGE.parent / "acquisition/feeds.py",
                    PACKAGE.parent / "acquisition/sources.py",
                    PACKAGE.parent / "queries/metrics.py",
                    PACKAGE.parent / "queries/service.py",
                    PACKAGE.parent / "queries/research.py",
                    PACKAGE.parent / "queries/tracking.py",
                    PACKAGE.parent / "queries/ranking.py",
                    PACKAGE.parent / "queries/coverage.py",
                    PACKAGE / "checks.py",
                )
            ]
            db.execute(
                "create table meta.dependencies(name varchar primary key, sha256 varchar)"
            )
            db.executemany("insert into meta.dependencies values(?,?)", dependencies)
            db.execute("commit")
            db.execute("checkpoint")
        checksum = sha(path)
        with control(root) as catalog:
            catalog.execute(
                "insert into versions values(?,?,?,0)", (version, generation, checksum)
            )
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return version


def publish(root, version, rollback=False):
    checksum = sha(path_for(root, version))
    with control(root) as db:
        db.execute("begin immediate")
        row = db.execute(
            "select base,checksum,published from versions where id=?", (version,)
        ).fetchone()
        if not row or row[1] != checksum:
            raise ValueError("unregistered or damaged candidate")
        generation, current = db.execute("select generation,id from active").fetchone()
        if rollback and version == current:
            return
        if rollback and not row[2]:
            raise ValueError("rollback requires previously published version")
        if not rollback and row[0] != generation:
            raise ValueError("stale candidate generation")
        _activate(db, generation, version)


def _activate(db, generation, version):
    db.execute(
        "insert or ignore into history select generation,id from active where id is not null"
    )
    db.execute("update active set generation=generation+1,id=?", (version,))
    db.execute("update versions set published=1 where id=?", (version,))
    db.execute("insert into history values(?,?)", (generation + 1, version))


def adopt(root, version, checksum, source=None):
    """Verify a shared snapshot and atomically activate it in this installation."""
    destination = path_for(root, version)
    if not isinstance(checksum, str) or not re.fullmatch("[0-9a-fA-F]{64}", checksum):
        raise ValueError("expected SHA-256 checksum")
    checksum = checksum.lower()
    base, _ = active(root)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        artifact = Path(tmp) / "incoming.duckdb"
        if source is None or Path(source).resolve() == destination.resolve():
            os.link(destination, artifact)
        else:
            shutil.copyfile(source, artifact)
        if sha(artifact) != checksum:
            raise ValueError("snapshot checksum mismatch")
        with duckdb.connect(
            str(artifact),
            read_only=True,
            config={**READ_CONFIG, "enable_external_access": False},
        ) as verify:
            metadata = verify.execute(
                "select id,schema_version,catalog_version from meta.snapshot"
            ).fetchall()
        if len(metadata) != 1 or metadata[0][0] != version:
            raise ValueError("embedded snapshot ID mismatch")
        if metadata[0][1] not in range(1, SCHEMA_VERSION + 1) or metadata[0][2] != 1:
            raise ValueError("unsupported snapshot format")
        with control(root) as db:
            db.execute("begin immediate")
            generation, current = db.execute(
                "select generation,id from active"
            ).fetchone()
            registered = db.execute(
                "select checksum from versions where id=?", [version]
            ).fetchone()
            if registered and registered[0] != checksum:
                raise ValueError("snapshot ID already registered with different bytes")
            if current != version and generation != base:
                raise ValueError("publication changed during adoption")
            try:
                os.link(artifact, destination)
            except FileExistsError:
                if not artifact.samefile(destination) and sha(destination) != checksum:
                    raise ValueError("snapshot destination contains different bytes")
            db.execute(
                "insert or ignore into versions values(?,?,?,0)",
                [version, generation, checksum],
            )
            if current != version:
                _activate(db, generation, version)


@contextmanager
def pin(root, version=None):
    if version is not None:
        identifier(version)
    token = uuid.uuid4().hex
    with control(root) as db:
        db.execute("begin immediate")
        if version is None:
            version = db.execute("select id from active").fetchone()[0]
        if (
            not version
            or not db.execute(
                "select 1 from versions where id=? and published=1", (version,)
            ).fetchone()
        ):
            raise SnapshotUnavailable("snapshot unavailable")
        db.execute("insert into leases values(?,?)", (token, version))
    try:
        yield version
    finally:
        with control(root) as db:
            db.execute("delete from leases where token=?", (token,))


def retire(root, version):
    path = path_for(root, version)
    with control(root) as db:
        db.execute("begin immediate")
        protected = db.execute("""select id from active union all select id from leases
                    union all select id from (select id from history group by id order by max(generation) desc limit 2)""").fetchall()
        if (version,) in protected:
            raise ValueError("active, previous, or leased snapshot")
        if not db.execute(
            "delete from versions where id=? and published=1 returning id", (version,)
        ).fetchone():
            raise ValueError("snapshot unavailable")
    # Adoption can re-register a shared file between retirement and cleanup.
    with control(root) as db:
        db.execute("begin immediate")
        if not db.execute("select 1 from versions where id=?", [version]).fetchone():
            path.unlink(missing_ok=True)


def open_version(root, version=None):
    version = active(root)[1] if version is None else identifier(version)
    if not version:
        raise SnapshotUnavailable("no published snapshot")
    with control(root) as db:
        if not db.execute(
            "select 1 from versions where id=? and published=1", (version,)
        ).fetchone():
            raise SnapshotUnavailable("snapshot unavailable")
    if not path_for(root, version).is_file():
        raise SnapshotUnavailable("published snapshot file missing")
    return version, duckdb.connect(
        str(path_for(root, version)),
        read_only=True,
        config=READ_CONFIG,
    )


def inputs(root, years):
    selected = []
    for p in sorted((root / "batches").glob("*.json")):
        key = p.stem
        if key.startswith(
            ("lahman-", "final-", "schedule-", "savant-", "register-")
        ) or key in {f"retrosheet-{y}" for y in years}:
            selected.append(json.loads(p.read_text()))
    keys = {r["key"] for r in selected}
    for year in years:
        if f"retrosheet-{year}" not in keys:
            raise ValueError(f"missing Retrosheet batch {year}")
    return selected


def normalized_years(root):
    years = []
    for p in sorted((root / "batches").glob("retrosheet-[0-9]*.json")):
        receipt = json.loads(p.read_text())
        if (partition(root, receipt) / "manifest.json").is_file():
            years.append(int(p.stem[-4:]))
    return years
