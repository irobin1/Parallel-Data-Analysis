"""Validate full run(s) from a result directory or ZIP and combine per-machine metrics."""
import argparse
import csv
import io
import json
import math
from pathlib import Path
import zipfile
from analysis import correct_result
from benchmark import ROOT, SIZES, INPUTS, sha, summary, save_csv
from verify import check


def get_files(path):
    names = ["metadata.json", "outputs.json", "runs.csv", "summary.csv"]
    if path.is_dir():
        return {n: (path/n).read_text(encoding="utf-8-sig") for n in names}
    with zipfile.ZipFile(path) as z:
        files = {}
        for name in names:
            matches = [f for f in z.namelist() if Path(f).name == name]
            check(len(matches) == 1, f"Expected one {name} in {path}")
            files[name] = z.read(matches[0]).decode("utf-8-sig")
        return files


def architecture(value):
    a = value.lower()
    if a in {"x86_64", "amd64", "x64"}:
        return "x86_64"
    if a in {"arm64", "aarch64"}:
        return "arm64"
    raise ValueError("Check machine architecture manually: "+value)


def validate(path):
    files = get_files(path)
    meta = json.loads(files["metadata.json"])
    info = meta["machine"]
    refs = json.loads((ROOT/"reference_results.json").read_text())["results"]
    required = {f:sha(ROOT/f) for f in ["analysis.py","benchmark.py","reference_results.json"]}
    check(meta["hashes"] == required, "Code or reference hashes differ. Check LF line endings.")
    check(meta["input_sha256"] in INPUTS and meta["method"] == "spawn", "Unexpected input or method")
    workers = [w for w in (1,2,4,8) if w <= info["available"]]
    check(not meta["quick"] and meta["sizes"] == SIZES and meta["workers"] == workers
          and meta["repeats"] == 5 and meta["warmups"] == 1, "Expected the full protocol")
    modes = [("sequential",1)] + [(m,w) for m in ["fresh","reused"] for w in workers]
    expected = {(n,m,w,i) for n in SIZES for m,w in modes for i in range(6)}
    outputs = json.loads(files["outputs.json"])
    runs = list(csv.DictReader(io.StringIO(files["runs.csv"])))
    for out, run in zip(outputs, runs, strict=True):
        k = tuple(out[f] for f in ["rows","mode","workers","run"])
        check(k in expected, f"Duplicate/unexpected row {k}")
        expected.remove(k)
        check(out["correct"] is True and correct_result(out["actual"], refs[str(k[0])]), k)
        check(all(str(out[x]) == run[x] for x in ("rows","mode","workers","run","correct","ms")), k)
        check(math.isfinite(out["ms"]) and out["ms"] > 0, k)
    check(not expected, "Missing rows")
    stats = summary(outputs)
    for x,y in zip(stats,csv.DictReader(io.StringIO(files["summary.csv"])),strict=True):
        for key, value in x.items():
            check(value == y[key] if key == "mode" else math.isclose(value,float(y[key])),key)
    arch = architecture(info["arch"])
    print("PASS:", path, arch, info["cpu"], len(outputs), "outputs including warm-ups")
    return meta, arch, stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, nargs="+", help="Extracted folder or full_*.zip")
    args = parser.parse_args()
    reports = [validate(path) for path in args.runs]
    if len(reports) == 1:
        print("Single validation only. A second architecture is still needed.")
        return
    check(len({arch for meta,arch,s in reports}) >= 2, "Same architecture. AMD64 and x86_64 are equivalent.")
    common = sorted(set.intersection(*(set(m["workers"]) for m,a,s in reports)))
    check(len(common) >= 2, "At least two common worker settings needed for scaling")
    rows = []
    for meta,arch,stats in reports:
        machine = meta["machine"]
        for row in stats:
            if row["workers"] in common:
                rows.append(dict(architecture=arch, cpu=machine["cpu"], os=machine["os"],
                                 python=machine["python"], utc=meta["start_utc"], **row))
    dest = ROOT/"results"/"comparison.csv"
    dest.parent.mkdir(exist_ok=True)
    save_csv(dest, rows)
    print("Shared worker counts:",common,"Saved:",dest)
    print("Check native CPU type and software versions. OS and hardware differences may affect timings.")


if __name__ == "__main__":
    main()
