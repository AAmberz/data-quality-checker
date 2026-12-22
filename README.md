# Data Quality Checker

Before I build a dashboard, I want to know which columns have blanks, whether the order IDs repeat and whether the dates make sense. This Python script checks a CSV or Excel file and leaves the original alone.

## Try it with six rows

From the project folder, run these commands with Python 3.10 or newer.

```sh
python -m pip install -r requirements.txt
python checker.py sample.csv --key order_id --date order_date
```

The [sample](sample.csv) is synthetic. Order 003 appears twice. One row has no order ID, and February 30 is an invalid date. You should see four blank cells in the report. A missing date counts as a blank, so it won’t inflate the invalid date count.

## Check a spreadsheet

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

Run `python -m unittest -v` to check the examples and edge cases.
