"""Check one CSV or Excel sheet without changing the original file."""

import argparse
import csv
import json
from datetime import date
from pathlib import Path
from zipfile import BadZipFile

import pandas as pd

from advanced import compare_tables, month_counts, numeric_check, percentage_check


def load_table(path, sheet=None):
    """Read headers as data so duplicate column names stay visible."""
    path = Path(path)
    if path.suffix.lower() == ".csv":
        if sheet is not None:
            raise ValueError("--sheet is only for Excel files")
        with path.open(encoding="utf-8-sig", newline="") as src:
            reader = csv.reader(src, strict=True)
            header = next(reader, [])
            data = []
            for number, row in enumerate(reader, start=2):
                if len(row) != len(header):
                    raise ValueError(
                        f"Record {number} has {len(row)} fields, expected {len(header)}"
                    )
                data.append(row)
        return pd.DataFrame(data, columns=header)
    if path.suffix.lower() == ".xlsx":
        raw = pd.read_excel(
            path, header=None, dtype=object, na_filter=False,
            sheet_name=0 if sheet is None else sheet, engine="openpyxl",
        )
        if raw.empty:
            raise ValueError("The worksheet is empty")
        frame = raw.iloc[1:].reset_index(drop=True)
        frame.columns = raw.iloc[0].tolist()
        return frame
    raise ValueError("Choose a .csv or .xlsx file")


def normalize(table):
    names = [str(name).strip() for name in table.columns]
    if not names or not all(names):
        raise ValueError("A header is blank or missing")
    if len({n.casefold() for n in names}) != len(names):
        raise ValueError("Duplicate headers after trimming and ignoring case")
    data = table.copy()
    data.columns = names
    for name in names:
        data[name] = data[name].astype("string").fillna("").str.strip()

    return data


def inspect_table(
    table, keys=(), dates=(), date_format="%Y-%m-%d", *,
    numeric=(), iqr=1.5, percentage=(), fraction=False, tolerance=0.01,
    monthly=(), previous=None,
):
    """Run the basic checks plus any requested column and comparison checks."""
    data = normalize(table)
    names = list(data.columns)
    if len(set(keys)) != len(keys):
        raise ValueError("Each key column must be named only once")
    for name in [*keys, *dates, *numeric, *percentage, *monthly]:
        if name not in data:
            raise ValueError(f"Unknown column: {name}")
    blank = data.eq("")
    result = {
        "rows": len(data),
        "columns": len(names),
        "duplicate_rows": int(data.duplicated().sum()),
        "blank_cells": int(blank.sum().sum()),
        "blanks_by_column": {n: int(blank[n].sum()) for n in names},
        "invalid_dates": {},
    }
    if keys:
        ids = data[list(keys)]
        incomplete = blank[list(keys)].any(axis=1)
        result["incomplete_keys"] = int(incomplete.sum())
        result["duplicate_keys"] = int(ids[~incomplete].duplicated().sum())
    if numeric:
        result["iqr_multiplier"] = iqr
        result["numeric"] = {n: numeric_check(data[n], iqr) for n in numeric}
    if percentage:
        result["percentage"] = percentage_check(data, percentage, fraction, tolerance)
    if previous is not None:
        result["comparison"] = compare_tables(data, normalize(previous), keys)
    if monthly:
        result["monthly"] = {}
    for name in dict.fromkeys([*dates, *monthly]):
        # Native Excel dates have already been parsed by the workbook reader.
        # Apply the requested string format only to the remaining text.
        source = table.iloc[:, names.index(name)]
        native = source.map(lambda cell: isinstance(cell, date)).astype(bool)
        values = data.loc[~blank[name] & ~native, name]
        parsed = pd.to_datetime(values, format=date_format, errors="coerce")
        result["invalid_dates"][name] = int(parsed.isna().sum())
        if name in monthly:
            result["monthly"][name] = month_counts(parsed, source[native & ~blank[name]])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--sheet", help="Worksheet name (default: first worksheet)")
    parser.add_argument("--key", action="append", default=[], help="Repeat for a composite key")
    parser.add_argument("--date", action="append", default=[], help="Date column to check")
    parser.add_argument("--date-format", default="%Y-%m-%d", help="Python date format")
    parser.add_argument("--output", type=Path, help="Save a new JSON file without overwriting")
    parser.add_argument("--numeric", action="append", default=[], help="Check numbers and outliers")
    parser.add_argument("--iqr", type=float, default=1.5, help="Outlier fence multiplier (default 1.5)")
    parser.add_argument("--monthly", action="append", default=[], help="Count rows and missing months")
    parser.add_argument("--percentage", nargs=3, default=[], metavar=("PART", "TOTAL", "RATE"))
    parser.add_argument("--fraction", action="store_true", help="Reported rate uses 0.25 for 25%%")
    parser.add_argument("--tolerance", type=float, default=0.01, help="Allowed error in percentage points")
    parser.add_argument("--compare", type=Path, help="Previous CSV or XLSX to compare by key")
    parser.add_argument("--compare-sheet", help="Worksheet in the previous file")
    args = parser.parse_args()
    if args.compare_sheet and not args.compare:
        parser.error("--compare-sheet requires --compare")
    if args.fraction and not args.percentage:
        parser.error("--fraction requires --percentage")
    try:
        data = load_table(args.file, args.sheet)
        previous = load_table(args.compare, args.compare_sheet) if args.compare else None
        report = inspect_table(
            data, args.key, args.date, args.date_format, numeric=args.numeric, iqr=args.iqr,
            monthly=args.monthly, percentage=args.percentage, fraction=args.fraction,
            tolerance=args.tolerance, previous=previous,
        )
        message = json.dumps(report, indent=2, ensure_ascii=False)
        if args.output:
            with args.output.open("x", encoding="utf-8") as out:
                out.write(message + "\n")
        print(message)
    except (OSError, ValueError, csv.Error, BadZipFile) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
