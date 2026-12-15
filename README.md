# Parallel Data Analysis for Large Datasets

ARTI 503, Group 6. This directory contains the sequential Pandas workload and the Python multiprocessing implementation for the NYC Taxi Trip Duration project.

## Reproduce the analysis

The Stage 3 run used native 64-bit CPython 3.13.5. Use the same version on the second machine when possible. Assignment 2 used Python 3.13.17. Keep the package versions in requirements.txt. Open a terminal **inside Stage3**.

1. Copy the unmodified file `Source/Data/train_analysis.csv` from the group's extracted Assignment 2 archive into `data/train_analysis.csv` locally. Only the three original columns used in the analysis are retained. The order and 1,458,644 source rows are preserved according to the group's provenance file. Alternatively, supply the original [NYC Taxi Trip Duration train.csv](https://www.kaggle.com/competitions/nyc-taxi-trip-duration/data) to both verify.py and benchmark.py with `--file "/path/to/train.csv"`. Download and extract the data separately. Both versions are checked against the group's recorded SHA-256 values.
2. Run the block below for your OS. The eight unit tests also work without the data.
3. Keep the printed full run ZIP. Each new run creates its own folder. Never upload the private input files, local environment, personal IDs or credentials through the GitHub website.

For the default local CSV, you can also double-click RUN_WINDOWS.bat on Windows or run `bash run_unix.sh` on macOS/Linux. Both launchers install the pinned packages into a project environment, run the tests and verification, and start the full measurement.

### Windows PowerShell

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe verify.py
.\.venv\Scripts\python.exe benchmark.py
```

### macOS or Linux

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
python verify.py
python benchmark.py
```

Use the virtual environment's Python for all further examples. In PowerShell substitute `.\.venv\Scripts\python.exe` for `python`. If 3.12 is installed instead, use `py -3.12` or `python3.12` for venv creation and record the version. For a short functional check, use `python benchmark.py --quick`. Quick runs do not count as full evidence.

## Reading the code

| File | Purpose |
| --- | --- |
| [analysis.py](analysis.py) | run_sequential_analysis, partition, analyse_chunk, run_parallel_analysis, merge_results and correct_result |
| [benchmark.py](benchmark.py) | Input checks, timing protocol, machine metadata, raw observations and summary |
| [verify.py](verify.py) | CSV streaming reference with Python integers and optional audits of earlier stages |
| [test_analysis.py](test_analysis.py) | Coverage, weighted means, real spawn pool, invalid splits, negative checks and metric arithmetic |
| [compare.py](compare.py) | Validates full records and combines comparable settings from two architectures |

Stage 1 named [the original repository](https://github.com/Waelaaq/ParallelProgramming) in its appendix. This implementation preserves the sequential function and the worker, merge and comparison functions from the group's Assignment 2 source. The partition logic is extracted and guarded. The pool may now be reused. The [unaltered Stage 1 script](stage1/sequential_benchmark.py) matches the SHA-256 recorded in Assignment 2. Its three separate operation timings exclude loading. It computes the full counts and means but only returns their group cardinalities alongside three duration statistics. Stage 3 returns complete dictionaries and a row count. It times the complete function call in both modes. The archived three-repeat averages are historical context. Use the new, matched five-repeat sequential means for speedup.

Running verify.py also imports the original Stage 1 function and compares all six returned results with Stage 3 at all four sizes. The optional commands below check an external original file or audit the historical trials.

```bash
python verify.py --stage1 "../sequential_benchmark.py"
python verify.py --assignment2 "../Assignment2_Group6/Assignment2_Group6"
```

Use the actual local paths. The second path must contain Source and Results. If a checksum fails, restore the original bytes, including line endings. Do not bypass validation or replace the expected values.

## Method and correctness

For N rows and P processes, partition i covers [floor(iN/P), floor((i+1)N/P)). The stop index is excluded. Exactly P nonempty tasks cover the prefix once. Pool.map assigns tasks dynamically, so a particular process may execute more than one. Workers return local duration totals, extrema, vendor counts, passenger counts and duration sums by vendor. Pool.map blocks until the partial results are available. The parent merges each partial once, then divides the total duration by the row count and each vendor's sum by that vendor's frequency. Only the parent writes the final dictionaries.

The reference file comes from Assignment 2. The independent check streams the input with csv.DictReader, accumulates Python integers and verifies each prefix. Each timed result is checked outside the timer. Counts, extrema and keys must match exactly. Means use math.isclose with relative tolerance 1e-12 and absolute tolerance 1e-9. The script stops on a mismatch.

## Measurements

- Use the first 10,000, 100,000, 500,000 and 1,000,000 rows. The pool sizes are 1, 2, 4 and 8 when available. A one-process pool includes multiprocessing overhead. Sequential means direct Pandas in the parent.
- One warm-up (run 0) per setting is excluded. Five trials contribute to the mean and sample standard deviation. Timings use perf_counter. Input loading, reference checks and output writing are excluded. Native numerical thread limits are requested before imports.
- Primary comparison: rotate direct and fresh-pool configurations per repeat. Fresh timings include partitioning, pool start, transfer, analysis, collection, pool teardown and merge.
- Secondary comparison: a new pool per worker count serves multiple requests. Workers report readiness before timing. Row sizes rotate. Timings retain input transfer and merging but exclude the one-time pool start and final shutdown. This phase runs later and does not isolate individual overheads.
- Speedup = mean sequential time / mean parallel time on the **same machine and prefix**. Worker efficiency (%) = 100 × speedup / P. Scaling can be read across workers at fixed N and across sizes at fixed P. Never average speedups from unrelated baselines.

## Evidence and architecture comparison

The [Stage 3 run](evidence/x86_64/summary.csv) was recorded on Windows 11 on 15 December 2026. The Intel Family 6 Model 151 processor reports six physical cores and twelve logical processors. Windows identifies the architecture as AMD64 (x86-64). It contains 180 measured outputs and 36 warm-ups. The [Assignment 2 table](evidence/assignment2/experiment_summary.csv) is a separate Windows x86-64 experiment. Both are x86-64. They do not establish an ARM comparison. The team should use native interpreters on the two machines, preferably under similar power and load conditions. On Apple Silicon, verify that the interpreter reports arm64. Avoid a translated x86 build.

Each full ZIP contains metadata.json, runs.csv, outputs.json and summary.csv. Record the CPU model, OS, physical and logical processor counts, Python and library versions. Virtual CPUs reported by a hosted runtime do not imply dedicated cores. Verify the CPU model locally if the OS only gives a family identifier.

```bash
python compare.py evidence/x86_64
python compare.py evidence/x86_64 "results/arm.zip"
python compare.py "results/intel.zip" "results/arm.zip"
```

The last two commands are alternatives. Use real full ZIP paths or copies renamed as shown. This checks all outputs, warm-ups, trial keys and summary arithmetic, then writes results/comparison.csv using common worker settings. A single input only runs validation. The comparison refuses two machines from the same architecture family and rejects quick runs. Review hardware and OS differences before attributing performance to the CPU. Keep final evidence in the course submission and link the reviewed Git commit. If using hosted measurements, disclose the runtime and any known costs or support.


## Measured performance on Windows 11

At one million rows, sequential Pandas averaged 21.82 ms. The fastest parallel setting used eight reused workers and averaged 33.61 ms (0.649× speedup and 8.12% efficiency). A fresh eight-worker pool averaged 707.93 ms. Pool reuse excludes setup and teardown from the timed request. Sequential execution had the lowest mean at all four sizes.

![Speedup by worker count on Windows 11](evidence/x86_64/speedup.png)

[Verification log](evidence/verification.txt) and [machine details](evidence/x86_64/metadata.json)
