"""Run with python -m streamlit run app.py."""

import csv
import hashlib
import json
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

import pandas as pd
import streamlit as st
from openpyxl.utils.exceptions import InvalidFileException

from checker import inspect_table, load_table


SAMPLE = Path(__file__).with_name("sample.csv")
FORMATS = {
    "YYYY-MM-DD": "%Y-%m-%d",
    "DD-MM-YYYY": "%d-%m-%Y",
    "DD/MM/YYYY": "%d/%m/%Y",
    "MM/DD/YYYY": "%m/%d/%Y",
    "YYYY/MM/DD": "%Y/%m/%d",
}


def worksheet_names(content):
    with ZipFile(BytesIO(content)) as archive:
        if sum(item.file_size for item in archive.infolist()) > 100 * 1024**2:
            raise ValueError("The expanded workbook is over 100 MB. Export one sheet as CSV.")
    with pd.ExcelFile(BytesIO(content), engine="openpyxl") as workbook:
        return workbook.sheet_names


def read_upload(content, suffix, sheet=None):
    if suffix not in {".xlsx", ".csv"}:
        raise ValueError("Choose a CSV or XLSX file.")
    # The CLI reader expects a path. Never use the original upload name as a path.
    with TemporaryDirectory() as folder:
        path = Path(folder) / ("input" + suffix)
        path.write_bytes(content)
        return load_table(path, sheet)


def source():
    choice = st.radio("Data source", ["Sample orders", "Upload a file"], horizontal=True)
    if choice == "Sample orders":
        return load_table(SAMPLE), "sample"

    file = st.file_uploader("CSV or Excel workbook", type=["csv", "xlsx"])
    if file is None:
        st.info("Choose a CSV or XLSX file to see the results here.")
        st.stop()
    if file.size > 20 * 1024**2:
        raise ValueError("Choose a file up to 20 MB.")
    content = file.getvalue()
    suffix = Path(file.name).suffix.lower()
    token = hashlib.sha256(content).hexdigest()
    sheet = None
    if suffix == ".xlsx":
        sheets = worksheet_names(content)
        if not sheets:
            raise ValueError("No worksheets found.")
        sheet = st.selectbox("Worksheet", sheets, key="sheet-" + token)
    return read_upload(content, suffix, sheet), f"{token}-{sheet}"


def show_results(report):
    cols = st.columns(4)
    for col, label, field in zip(
        cols, ["Rows", "Columns", "Blank cells", "Duplicate rows"],
        ["rows", "columns", "blank_cells", "duplicate_rows"],
    ):
        col.metric(label, f"{report[field]:,}", border=True)

    if "duplicate_keys" in report:
        st.caption(
            f"Repeated keys: {report['duplicate_keys']:,}   ·   "
            f"Incomplete keys: {report['incomplete_keys']:,}   ·   "
            "Each repeat counts once after the first occurrence."
        )

    st.subheader("Column checks")
    fields = []
    for name, count in report["blanks_by_column"].items():
        share = count / report["rows"] if report["rows"] else None
        fields.append({
            "Column": name,
            "Blank cells": count,
            "Blank share": f"{share:.1%}" if share is not None else "—",
            "Invalid dates": report["invalid_dates"].get(name),
        })
    stats = pd.DataFrame(fields)
    stats["Invalid dates"] = stats["Invalid dates"].astype("Int64")
    st.dataframe(stats, hide_index=True, width="stretch")
    st.caption("Only selected date columns are checked. Blank dates count as blanks.")
    st.download_button(
        "Download JSON report", json.dumps(report, indent=2, ensure_ascii=False),
        file_name="checks.json", mime="application/json", type="primary",
    )


def main():
    st.set_page_config(page_title="Data Quality Checker", page_icon=":material/fact_check:", layout="wide")
    with st.sidebar:
        st.header("Data & checks")
    st.title("Data Quality Checker")
    st.write("Check a spreadsheet for missing values, repeated records and dates that don’t make sense.")
    try:
        with st.sidebar:
            table, token = source()
        # Check the header before presenting potentially ambiguous column choices.
        inspect_table(table.head(0))
        names = [str(name).strip() for name in table.columns]
        sample = token == "sample"
        with st.sidebar:
            keys = st.multiselect(
                "Key columns", names, default=["order_id"] if sample else [],
                key="keys-" + token, help="Choose columns that together identify one row.",
            )
            dates = st.multiselect(
                "Date columns", names, default=["order_date"] if sample else [], key="dates-" + token,
            )
            fmt = st.selectbox("Text date format", list(FORMATS), disabled=not dates, key="fmt-" + token)
            st.divider()
            st.caption("The report includes column names and counts. It leaves out individual cell values.")
        report = inspect_table(table, keys, dates, FORMATS[fmt])
    except UnicodeDecodeError:
        st.error("Save the CSV as UTF-8 and try again.")
        return
    except (BadZipFile, InvalidFileException, KeyError, OSError, csv.Error):
        st.error("Couldn’t read the file. Check the format or export a fresh copy.")
        return
    except ValueError as error:
        st.error(str(error))
        return

    if sample:
        st.info("Sample orders · Order 003 appears twice. February 30 is the invalid date.")
    if not report["rows"]:
        st.warning("The file has a header but no data rows.")
    show_results(report)
    if st.checkbox("Show the first 10 rows", key="preview-" + token):
        preview = table.head(10).copy()
        preview.columns = names
        st.dataframe(preview.astype("string"), hide_index=True, width="stretch")


if __name__ == "__main__":
    main()
