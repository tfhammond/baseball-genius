"""Fixed closed-loop service workload with correctness checks. OS page cache is uncontrolled."""

import json
import os
import platform
import resource
import statistics
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import duckdb

from ..queries.service import Service
from ..database.snapshots import ROOT, active, path_for
from ..acquisition.sources import write_json

DOCS = Path(__file__).resolve().parents[2] / "documentation/ingestion"


def main():
    names = ["stints", "dodgers", "contains", "walks"]
    requests = [
        json.loads((DOCS / "examples" / (name + ".json")).read_text()) for name in names
    ]
    version = active()[1]
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        service = Service(evidence_root=tmp)

        def run(index):
            fn = (
                service.analyze_events
                if "template" in requests[index]
                else service.query_stats
            )
            started = time.perf_counter()
            result = fn(dict(requests[index], snapshot_id=version))
            return (
                time.perf_counter() - started,
                result.get("analysis"),
                result.get("rows"),
                result["delivery"],
                service.last_timings()["queue"],
            )

        expected = []
        for index, name in enumerate(names):
            _, status, rows, delivery, _ = run(index)
            if name == "dodgers" and status == "partial":
                assert rows[0]["cells"]["slg"]["status"] == "valid"
                assert rows[1]["cells"]["slg"]["status"] == "incomplete"
            else:
                assert status == "complete", name
            assert delivery == "completed"
            expected.append((status, rows))
        runs = []
        for users in (1, 20):
            gate = Barrier(users)

            def worker(user):
                gate.wait()
                return [
                    (idx, run(idx))
                    for idx in [(user + i) % len(names) for i in range(len(names))]
                ]

            started = time.perf_counter()
            with ThreadPoolExecutor(users) as pool:
                observations = [
                    v for subset in pool.map(worker, range(users)) for v in subset
                ]
            elapsed = time.perf_counter() - started
            seconds = sorted(o[1][0] for o in observations)
            runs.append(
                dict(
                    users=users,
                    requests=len(seconds),
                    seconds=elapsed,
                    requests_per_second=len(seconds) / elapsed,
                    errors=sum(
                        (status, rows) != expected[idx]
                        for idx, (_, status, rows, _, _) in observations
                    ),
                    cancelled=sum(
                        delivery == "cancelled"
                        for _, (_, _, _, delivery, _) in observations
                    ),
                    mean_queue=statistics.mean(o[1][4] for o in observations),
                    mean_nonqueue=statistics.mean(
                        o[1][0] - o[1][4] for o in observations
                    ),
                    p50=statistics.median(seconds),
                    p95=seconds[(95 * len(seconds) - 1) // 100],
                    p99=seconds[(99 * len(seconds) - 1) // 100],
                    maximum=max(seconds),
                )
            )
        report = dict(
            snapshot=version,
            bytes=path_for(ROOT, version).stat().st_size,
            duckdb=duckdb.__version__,
            python=platform.python_version(),
            platform=platform.platform(),
            cpu_count=os.cpu_count(),
            ram_bytes=os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"),
            workload=names,
            cache="one warmup per request, uncontrolled OS page cache",
            workers=4,
            threads_per_request=1,
            think_time=0,
            arrival="synchronized clients, four sequential requests each",
            runs=runs,
            peak_process_rss_platform_units=resource.getrusage(
                resource.RUSAGE_SELF
            ).ru_maxrss,
        )
        write_json(DOCS / "reports" / "benchmark.json", report)
        print(json.dumps(runs, indent=2))
        if any(run["errors"] for run in runs):
            raise SystemExit(1)


if __name__ == "__main__":
    main()
