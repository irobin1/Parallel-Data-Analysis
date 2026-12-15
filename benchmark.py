"""Measure the Stage 1 workload with fresh pools and with reusable pools."""
import argparse
import csv
import hashlib
import json
import multiprocessing as mp
import platform
import shutil
import statistics
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from analysis import pd, run_sequential_analysis, run_parallel_analysis, correct_result
import numpy as np
import psutil

ROOT = Path(__file__).resolve().parent
SIZES = [10000, 100000, 500000, 1000000]
COLS = ["vendor_id", "passenger_count", "trip_duration"]
INPUTS = {
    "3a42299bd415b242b2acede15dc14e7ecb9bb8dc0e5c21bbd82b02e79fe14bbf": "Assignment 2 projection",
    "fc8c777a4ab99a362d8b6b6f2038ff8a2c4625b9593248a47352d0d26fa99927": "Stage 1 train.csv",
}


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def load_input(path):
    if not path.is_file():
        raise SystemExit("Copy Assignment 2 Source/Data/train_analysis.csv to data/ or use --file PATH.")
    digest = sha(path)
    if digest not in INPUTS:
        raise SystemExit("Unrecognised CSV checksum. Use the unchanged file from Assignment 2 or Stage 1.")
    data = pd.read_csv(path, usecols=COLS, nrows=max(SIZES), dtype="int64")[COLS]
    ref = ROOT / "reference_results.json"
    if sha(ref) != "a1b4f74e618c4e48662066753085935f6d7755fb350d59f0a98bd9317eaf5719":
        raise SystemExit("Restore the unmodified reference_results.json (LF line endings).")
    refs = json.loads(ref.read_text(encoding="utf8"))["results"]
    for n in SIZES:
        if not correct_result(run_sequential_analysis(data.iloc[:n]), refs[str(n)]):
            raise RuntimeError(f"Precheck failed at {n} rows")
    return data, refs, digest


def machine():
    name = platform.processor()
    if platform.system() == "Linux":
        p = Path("/proc/cpuinfo")
        if p.exists():
            name = next((s.split(":", 1)[1].strip() for s in p.read_text().splitlines()
                         if s.startswith("model name")), name)
    if platform.system() == "Darwin":
        name = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"],
                              capture_output=True, text=True).stdout.strip() or name
    try:
        available = len(psutil.Process().cpu_affinity())
    except (AttributeError, psutil.Error, NotImplementedError):
        available = psutil.cpu_count() or 1
    return dict(os=platform.system(), release=platform.release(), arch=platform.machine(),
                cpu=name, physical_reported=psutil.cpu_count(False), logical=psutil.cpu_count(),
                available=available, ram_GiB=round(psutil.virtual_memory().total / 2**30, 2),
                python=platform.python_version(), pandas=pd.__version__, numpy=np.__version__,
                psutil=psutil.__version__)


def summary(rows):
    groups = {}
    for x in rows:
        if not x["correct"]:
            raise ValueError("Invalid output")
        if x["run"] > 0:
            key = (x["rows"], x["mode"], x["workers"])
            groups.setdefault(key, []).append(x["ms"])
    result = []
    for (n, mode, w), times in sorted(groups.items()):
        mean = statistics.mean(times)
        speed = statistics.mean(groups[n, "sequential", 1]) / mean
        result.append(dict(rows=n, mode=mode, workers=w, passed=len(times), mean_ms=mean,
                           sd_ms=statistics.stdev(times), speedup=speed, efficiency_pct=100*speed/w))
    return result


def save_csv(path, rows):
    with path.open("w", encoding="utf8", newline="") as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]))
        out.writeheader()
        out.writerows(rows)


def signal_ready(queue):
    queue.put(True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=ROOT / "data" / "train_analysis.csv")
    parser.add_argument("--quick", action="store_true", help="10k only, 2 repeats, up to 2 workers")
    args = parser.parse_args()
    data, refs, digest = load_input(args.file)
    info = machine()
    sizes = SIZES[:1] if args.quick else SIZES
    repeats = 2 if args.quick else 5
    workers = [w for w in [1, 2, 4, 8] if w <= info["available"] and (not args.quick or w <= 2)]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    meta = dict(machine=info, start_utc=stamp, quick=args.quick, input_sha256=digest,
                input_source=INPUTS[digest], sizes=sizes, workers=workers, repeats=repeats,
                warmups=1, method="spawn", native_thread_limit_requested=1,
                hashes={f: sha(ROOT / f) for f in ["analysis.py", "benchmark.py", "reference_results.json"]})
    records, outputs = [], []
    print(info, flush=True)

    def measure(n, mode, w, run, pool=None):
        df = data.iloc[:n]
        start = perf_counter()
        if mode == "sequential":
            actual = run_sequential_analysis(df)
        else:
            actual = run_parallel_analysis(df, w, pool)
        elapsed = (perf_counter() - start) * 1000
        if not correct_result(actual, refs[str(n)]):
            raise RuntimeError(f"Wrong answer: {n}, {mode}, {w}, {run}. {actual}")
        record = dict(rows=n, mode=mode, workers=w, run=run, correct=True, ms=elapsed)
        records.append(record)
        outputs.append(dict(**record, actual=actual))

    for n in sizes:
        settings = [("sequential", 1)] + [("fresh", w) for w in workers]
        for run in range(repeats+1):
            i = run % len(settings)
            for mode, w in settings[i:]+settings[:i]:
                measure(n, mode, w, run)
        print(f"Sequential and fresh passed: {n:,} rows", flush=True)

    # Secondary experiment. Start all workers before the first warm-up.
    ctx = mp.get_context("spawn")
    for w in workers:
        ready = ctx.Queue()
        try:
            with ctx.Pool(w, initializer=signal_ready, initargs=(ready,)) as pool:
                for _ in range(w):
                    ready.get(timeout=180)
                for run in range(repeats+1):
                    i = run % len(sizes)
                    for n in sizes[i:]+sizes[:i]:
                        measure(n, "reused", w, run, pool)
        finally:
            ready.close()
            ready.join_thread()
        print(f"Reused passed: {w} worker(s)", flush=True)

    folder = ROOT / "results" / (("quick_" if args.quick else "full_")+info["arch"]+"_"+stamp)
    folder.mkdir(parents=True)
    save_csv(folder/"runs.csv", records)
    save_csv(folder/"summary.csv", summary(records))
    for name, obj in [("metadata", meta), ("outputs", outputs)]:
        (folder/(name+".json")).write_text(json.dumps(obj, indent=2), encoding="utf8")
    print("PASS. Measured trials:", sum(r["run"] > 0 for r in records))
    print(shutil.make_archive(str(folder), "zip", folder.parent, folder.name))


if __name__ == "__main__":
    mp.freeze_support()
    main()
