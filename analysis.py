"""Group 6 full workload, adapted from Assignment 2. Inputs are nonempty integer frames."""
import math
import multiprocessing as mp
import os

for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
             "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[name] = "1"

import pandas as pd


def series_counts(series):
    result = {}
    for key, value in series.items():
        result[str(key)] = int(value)
    return result


def run_sequential_analysis(df):
    results = {}
    results["row_count"] = len(df)
    results["trip_duration_average"] = float(df["trip_duration"].mean())
    results["trip_duration_min"] = int(df["trip_duration"].min())
    results["trip_duration_max"] = int(df["trip_duration"].max())
    results["vendor_counts"] = series_counts(df["vendor_id"].value_counts(sort=False))
    results["passenger_counts"] = series_counts(df["passenger_count"].value_counts(sort=False))
    results["vendor_mean_duration"] = {}
    grouped = df.groupby("vendor_id", sort=False)["trip_duration"].mean()
    for vendor, average in grouped.items():
        results["vendor_mean_duration"][str(vendor)] = float(average)
    return results


def analyse_chunk(df):
    result = {}
    result["rows"] = len(df)
    result["sum"] = int(df["trip_duration"].sum())
    result["min"] = int(df["trip_duration"].min())
    result["max"] = int(df["trip_duration"].max())
    result["vendor_counts"] = series_counts(df["vendor_id"].value_counts(sort=False))
    result["passenger_counts"] = series_counts(df["passenger_count"].value_counts(sort=False))
    result["vendor_sums"] = series_counts(df.groupby("vendor_id", sort=False)["trip_duration"].sum())
    return result


def merge_results(parts):
    total_rows = 0
    total_duration = 0
    vendor_counts = {}
    passenger_counts = {}
    vendor_sums = {}
    for part in parts:
        total_rows += part["rows"]
        total_duration += part["sum"]
        for vendor, count in part["vendor_counts"].items():
            vendor_counts[vendor] = vendor_counts.get(vendor, 0) + count
        for passengers, count in part["passenger_counts"].items():
            passenger_counts[passengers] = passenger_counts.get(passengers, 0) + count
        for vendor, duration in part["vendor_sums"].items():
            vendor_sums[vendor] = vendor_sums.get(vendor, 0) + duration

    results = {}
    results["row_count"] = total_rows
    results["trip_duration_average"] = total_duration / total_rows
    results["trip_duration_min"] = min(part["min"] for part in parts)
    results["trip_duration_max"] = max(part["max"] for part in parts)
    results["vendor_counts"] = vendor_counts
    results["passenger_counts"] = passenger_counts
    results["vendor_mean_duration"] = {}
    for vendor in vendor_counts:
        results["vendor_mean_duration"][vendor] = vendor_sums[vendor] / vendor_counts[vendor]
    return results


def partition(df, workers):
    n = len(df)
    if not 1 <= workers <= n:
        raise ValueError("Need 1 <= workers <= rows")
    return [df.iloc[i * n // workers : (i + 1) * n // workers]
            for i in range(workers)]


def run_parallel_analysis(df, workers, pool=None):
    chunks = partition(df, workers)
    if pool is None:
        with mp.get_context("spawn").Pool(workers) as fresh:
            parts = fresh.map(analyse_chunk, chunks, chunksize=1)
    else:
        parts = pool.map(analyse_chunk, chunks, chunksize=1)
    return merge_results(parts)


def correct_result(actual, expected):
    for key in ["row_count", "trip_duration_min", "trip_duration_max", "vendor_counts", "passenger_counts"]:
        if actual[key] != expected[key]:
            return False
    if not math.isclose(actual["trip_duration_average"], expected["trip_duration_average"], rel_tol=1e-12, abs_tol=1e-9):
        return False
    if actual["vendor_mean_duration"].keys() != expected["vendor_mean_duration"].keys():
        return False
    for vendor in expected["vendor_mean_duration"]:
        if not math.isclose(actual["vendor_mean_duration"][vendor], expected["vendor_mean_duration"][vendor], rel_tol=1e-12, abs_tol=1e-9):
            return False
    return True
