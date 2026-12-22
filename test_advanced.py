import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

from checker import inspect_table, main


class AdvancedChecks(unittest.TestCase):
    def test_numbers_skip_blanks_and_reject_nonfinite_values(self):
        frame = pd.DataFrame({"x": ["", " ", "NA", "NaN", "inf", "-inf", 1, 2, 3, 4, 50]})
        result = inspect_table(frame, numeric=["x"])
        self.assertEqual(result["blank_cells"], 2)
        self.assertEqual(result["numeric"]["x"], {"invalid": 4, "valid": 5, "outliers": 1})
        self.assertEqual(inspect_table(frame, numeric=["x"], iqr=30)["numeric"]["x"]["outliers"], 0)

    def test_small_samples_and_invalid_settings(self):
        data = pd.DataFrame({"x": [1, 2, 3]})
        self.assertIsNone(inspect_table(data, numeric=["x"])["numeric"]["x"]["outliers"])
        for options in [{"iqr": 0}, {"iqr": float("nan")}, {"monthly": ["unknown"]}]:
            with self.assertRaises(ValueError):
                inspect_table(data, numeric=["x"], **options)

    def test_percentage_outcomes(self):
        rows = [(1, 3, "33.33%"), (1, 4, 27), (0, 0, 0), ("", 3, 4),
                ("x", 4, 5), (1, 2, "inf"), (0, 2, "0%")]
        cols = ["part", "total", "share"]
        df = pd.DataFrame(rows, columns=cols)
        result = inspect_table(df, percentage=cols)["percentage"]
        self.assertEqual(result["checked"], 3)
        self.assertEqual(result["mismatched"], 1)
        self.assertEqual(result["zero_denominator"], 1)
        self.assertEqual(result["missing"], 1)
        self.assertEqual(result["invalid"], 2)
        with self.assertRaises(ValueError):
            inspect_table(df, percentage=cols, tolerance=-1)

    def test_excel_fraction(self):
        frame = pd.DataFrame({"a": [1, 1], "b": [4, 4], "c": [0.25, 0.26]})
        check = inspect_table(frame, percentage=["a", "b", "c"], fraction=True)["percentage"]
        self.assertEqual(check["mismatched"], 1)

    def test_months_across_years(self):
        data = pd.DataFrame({"d": [date(2025, 11, 1), "05/02/2026", "31/02/2026", "", "11/11/2025"]})
        report = inspect_table(data, monthly=["d"], date_format="%d/%m/%Y")
        self.assertEqual(report["invalid_dates"]["d"], 1)
        monthly = report["monthly"]["d"]
        self.assertEqual(monthly["missing_months"], ["2025-12", "2026-01"])
        self.assertEqual(monthly["rows_by_month"], {"2025-11": 2, "2025-12": 0, "2026-01": 0, "2026-02": 1})
        empty = inspect_table(data.iloc[2:4], monthly=["d"])
        self.assertEqual(empty["monthly"]["d"]["rows_by_month"], {})

    def test_composite_keys_and_changed_headers(self):
        old = pd.DataFrame({"id": ["01", "01", "02"], "line": [1, 2, 1], "x": ["a", "b", "c"], "old": 1})
        now = pd.DataFrame({"id": ["01", "1", "01"], "line": [2, 1, 1], "x": [" d ", "c", " a "], "new": 2})
        result = inspect_table(now, keys=["id", "line"], previous=old)["comparison"]
        self.assertEqual(result["matched_rows"], 2)
        self.assertEqual(result["added_rows"], 1)
        self.assertEqual(result["removed_rows"], 1)
        self.assertEqual(result["changed_rows"], 1)
        self.assertEqual(result["changes_by_column"], {"x": 1})
        self.assertEqual(result["added_columns"], ["new"])
        self.assertEqual(result["removed_columns"], ["old"])

    def test_comparison_rejects_ambiguous_matches(self):
        frame = pd.DataFrame({"id": ["A"]})
        for previous in [pd.DataFrame({"id": ["A", "A "]}), pd.DataFrame({"id": [""]}),
                         pd.DataFrame({"ID": ["A"]})]:
            with self.assertRaises(ValueError):
                inspect_table(frame, keys=["id"], previous=previous)
        with self.assertRaises(ValueError):
            inspect_table(frame, previous=frame)
        self.assertEqual(inspect_table(frame, ["id"], previous=frame)["comparison"]["changed_rows"], 0)

    def test_cli_report_omits_row_values(self):
        with tempfile.TemporaryDirectory() as folder:
            now, old = (Path(folder) / name for name in ["now.csv", "old.csv"])
            now.write_text("id,a,b,c\nPRIVATE_ID,1,2,50\n", encoding="utf-8")
            old.write_text("id,a,b,c\nPRIVATE_ID,1,2,55\n", encoding="utf-8")
            args = ["checker.py", str(now), "--key", "id", "--compare", str(old),
                    "--percentage", "a", "b", "c", "--numeric", "a"]
            with patch("sys.argv", args), redirect_stdout(io.StringIO()) as out:
                main()
            self.assertNotIn("PRIVATE_ID", out.getvalue())
            result = json.loads(out.getvalue())
            self.assertEqual(result["comparison"]["changed_rows"], 1)
            self.assertEqual(result["percentage"]["mismatched"], 0)

    def test_advanced_controls(self):
        app = AppTest.from_file(str(Path(__file__).with_name("app.py")), default_timeout=30).run()
        app.multiselect[2].set_value(["amount"])
        app.toggle[0].set_value(True).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.dataframe[0].value.loc[3, "Invalid numbers"], 0)
        self.assertEqual(app.dataframe[1].value["Rows"].tolist(), [1, 3])

    def test_two_uploads(self):
        app = AppTest.from_file(str(Path(__file__).with_name("app.py")), default_timeout=30).run()
        app.radio[0].set_value("Upload a file").run()
        upload = app.get("file_uploader")[0]
        if not hasattr(upload, "upload"):
            self.skipTest("This Streamlit version lacks upload simulation.")
        upload.upload("now.csv", b"part,total,rate,id\n1,4,25,A\n", "text/csv").run()
        app.multiselect[0].set_value(["id"])
        app.toggle[1].set_value(True)
        app.toggle[2].set_value(True).run()
        app.get("file_uploader")[1].upload("old.csv", b"part,total,rate,id\n1,4,23,A\n", "text/csv").run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        self.assertIn("0 mismatches in 1 checked", app.text[0].value)
        self.assertIn("Changed 1 of 1", app.text[1].value)


if __name__ == "__main__":
    unittest.main()
