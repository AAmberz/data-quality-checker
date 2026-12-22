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

The JSON report includes counts, column names, check settings and any requested month labels. It leaves out individual records. If the output file exists, choose a new name.

## Check an export before you refresh a dashboard

Open **Advanced checks** in the sidebar, or try this on the sample file.

```sh
python checker.py sample.csv --numeric amount --monthly order_date
```

You should get one row in February and three in March. The blank date and February 30 stay out of the monthly counts. If an entire month is missing between the first and last valid dates, it shows up with zero rows. In the app, pick your date columns before switching on the monthly check.

For amounts, the checker counts nonblank entries it can’t read as finite numbers. It also flags values more than 1.5 interquartile ranges below the first quartile or above the third. A large order may be genuine, so check it before making a correction. Use `--iqr 3` for a wider range. With fewer than four valid numbers the outlier count is left unset.

### Check a calculated percentage

Suppose a file lists returned orders, total orders and the return rate.

```sh
python checker.py orders.csv --percentage returned orders return_rate
```

For 3 returns out of 12 orders, the expected rate is 25. Both `25` and `25%` work. If the sheet stores that value as `0.25`, use `--fraction`. The default tolerance is 0.01 percentage points. For rates rounded to a whole percent, try `--tolerance 0.5`. The report lists missing inputs, zero denominators and invalid numbers separately from mismatches.

### Compare two versions of a file

```sh
python checker.py latest.csv --compare earlier.xlsx --compare-sheet Orders --key order_id --key line_id
```

Put the latest file first. Each key must identify one row in each file where it appears. If the comparison stops, check for blank or repeated keys. The sample file deliberately has both.

The report counts added and removed rows, then checks shared columns for changes on matching rows. It lists new and removed columns separately. Row order doesn’t matter. Values are compared as trimmed text, so `01` and `1` differ. Column names are case-sensitive after trimming.

## Run the tests

Run `python -m unittest discover -v` from the project folder. GitHub Actions runs the same checks on Python 3.10, 3.11 and 3.12 for pushes and pull requests. Open the Tests badge above to see which check failed and read the error message.
