"""Optional checks on trimmed text columns. Reports never include record keys."""

import math
from collections import Counter

import numpy as np
import pandas as pd


def numbers(column):
    values = pd.to_numeric(column, errors="coerce").astype("float64")
    return values.where(np.isfinite(values))


def numeric_check(column, multiplier):
    if not math.isfinite(multiplier) or multiplier <= 0:
        raise ValueError("The IQR multiplier must be positive and finite.")
    values = numbers(column)
    valid = values.dropna()
    result = {
        "invalid": int((column.ne("") & values.isna()).sum()),
        "valid": len(valid),
        "outliers": None,
    }
    if len(valid) >= 4:
        low, high = valid.quantile([0.25, 0.75])
        margin = (high - low) * multiplier
        result["outliers"] = int((~valid.between(low - margin, high + margin)).sum())
    return result


def percentage_check(data, columns, fraction, tolerance):
    if len(columns) != 3 or len(set(columns)) != 3:
        raise ValueError("Choose three different columns for the percentage check.")
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("Tolerance must be a finite number of percentage points, at least zero.")
    part, total, rate = columns
    numerator = numbers(data[part])
    denominator = numbers(data[total])
    observed = numbers(data[rate]) * 100 if fraction else numbers(
        data[rate].str.removesuffix("%").str.strip()
    )
    expected = numerator / denominator.where(denominator.ne(0)) * 100
    # Assign one outcome per row, even when multiple fields are unusable.
    missing = data[list(columns)].eq("").any(axis=1)
    zero = ~missing & denominator.eq(0)
    usable = np.isfinite(expected) & np.isfinite(observed)
    invalid = ~missing & ~zero & ~usable
    matches = np.isclose(expected, observed, atol=tolerance, rtol=0)
    return {
        "numerator": part, "denominator": total, "reported": rate,
        "scale": "fraction" if fraction else "percent",
        "tolerance_points": tolerance,
        "missing": int(missing.sum()), "zero_denominator": int(zero.sum()),
        "invalid": int(invalid.sum()), "checked": int(usable.sum()),
        "mismatched": int((usable & ~matches).sum()),
    }


def month_counts(parsed, native):
    counts = Counter((d.year, d.month) for dates in (parsed.dropna(), native) for d in dates)
    if not counts:
        return {"rows_by_month": {}, "missing_months": []}
    year, month = min(counts)
    last = max(counts)
    rows = {}
    while (year, month) <= last:
        rows[f"{year:04d}-{month:02d}"] = counts[year, month]
        year, month = year + (month == 12), month % 12 + 1
    return {"rows_by_month": rows, "missing_months": [m for m, n in rows.items() if not n]}


def compare_tables(current, previous, keys):
    """Match rows by complete unique keys, comparing shared fields as text."""
    if not keys:
        raise ValueError("Select at least one key column to compare files.")
    for label, frame in [("Current", current), ("Previous", previous)]:
        if any(k not in frame for k in keys):
            raise ValueError(f"{label} file is missing a key column.")
        ids = frame[list(keys)]
        if ids.eq("").any().any() or ids.duplicated().any():
            raise ValueError(f"{label} file needs unique, nonblank keys for comparison.")
    now = current.set_index(list(keys))
    before = previous.set_index(list(keys))
    common = now.index.intersection(before.index, sort=False)
    fields = now.columns.intersection(before.columns, sort=False)
    differences = now.loc[common, fields].ne(before.loc[common, fields])
    return {
        "key_columns": list(keys),
        "added_columns": [c for c in now if c not in before],
        "removed_columns": [c for c in before if c not in now],
        "added_rows": len(now) - len(common),
        "removed_rows": len(before) - len(common),
        "matched_rows": len(common),
        "changed_rows": int(differences.any(axis=1).sum()),
        "changes_by_column": {c: int(differences[c].sum()) for c in fields},
    }
