# Data Quality Checker

[![Tests](https://github.com/AAmberz/data-quality-checker/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/AAmberz/data-quality-checker/actions/workflows/tests.yml)

Before I build a dashboard, I want to know which columns have blanks, whether the order IDs repeat and whether the dates make sense. You can run these checks in your browser or from the command line. Both use the same Python code and leave the original file alone.

## Open the app locally

From the project folder, run these commands with Python 3.10 or newer.

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
```

Streamlit opens a browser tab with six [sample rows](sample.csv). Order 003 appears twice. One row has no order ID, and February 30 is an invalid date. You should see four blank cells in the report. A missing date counts as a blank, so it won’t inflate the invalid date count.

Choose **Upload a file** in the sidebar to try your own CSV or XLSX file (up to 20 MB). Pick a worksheet if needed, then choose the columns that identify a row and any dates to check. The numbers update as you go.

Use **Download JSON report** to save the counts. The row preview is off by default. Files go to the local Python process, which removes its temporary copy after reading it. Press Ctrl+C in the terminal to stop the app.

## Use the command line

```sh
python checker.py sample.csv --key order_id --date order_date
```

For an Excel workbook with more than one line per order, try this command.

```sh
python checker.py sales.xlsx --sheet Orders --key order_id --key line_id --date order_date --output checks.json
```

An order can have several line items, so a repeated order ID alone may be fine. Repeating the same order ID and line ID is worth investigating. Use both columns as a key to catch that case.

- The first row supplies the column names. Blank headers and duplicate headers stop the check.
- The checker trims surrounding whitespace and preserves text such as `NA`, `NULL` and `001`.
- A duplicate counts once for each occurrence after the first. Incomplete keys are counted separately.
- Text dates default to `YYYY-MM-DD`. For day-first dates, use `--date-format "%d-%m-%Y"`. Native Excel date cells are recognized separately.
- CSV files must use UTF-8 and comma separators. For XLSX files the first worksheet is used unless you supply a name. Leading zeros added only by Excel formatting may be lost.

The JSON report contains counts and column names. It omits individual cell values. If the output file exists, choose a new name.

## Run the tests

Run `python -m unittest discover -v` from the project folder. GitHub Actions runs the same checks on Python 3.10, 3.11 and 3.12 for pushes and pull requests. Open the Tests badge above to see which check failed and read the error message.
