import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from checker import inspect_table, load_table, main


class TableChecks(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "input.csv"

    def csv(self, text):
        self.path.write_text(text, encoding="utf-8")
        return load_table(self.path)

    def test_sample(self):
        report = inspect_table(load_table("sample.csv"), ["order_id"], ["order_date"])
        self.assertEqual(report["rows"], 6)
        self.assertEqual(report["blank_cells"], 4)
        self.assertEqual(report["duplicate_rows"], 1)
        self.assertEqual(report["duplicate_keys"], 1)
        self.assertEqual(report["incomplete_keys"], 1)
        self.assertEqual(report["invalid_dates"], {"order_date": 1})

    def test_composite_key_skips_blanks_and_keeps_leading_zeros(self):
        data = self.csv("id,city\n1,A\n01,A\n1,B\n 1 ,B\n,C\n,C\n")
        result = inspect_table(data, ["id", "city"])
        self.assertEqual(result["duplicate_keys"], 1)
        self.assertEqual(result["incomplete_keys"], 2)

    def test_literal_markers_and_quoted_comma(self):
        data = self.csv('\ufeffname,code\n"one, two",NA\nsecond,NULL\nthird,0\n')
        self.assertEqual(inspect_table(data)["blank_cells"], 0)

    def test_invalid_headers(self):
        for header in ("ID, id ", "ID,", ","):
            with self.subTest(header=header), self.assertRaises(ValueError):
                inspect_table(self.csv(header + "\n1,A\n"))

    def test_wrong_field_count(self):
        with self.assertRaisesRegex(ValueError, "Record 2"):
            self.csv("id,city\n1\n")

    def test_unknown_key(self):
        with self.assertRaisesRegex(ValueError, "Unknown"):
            inspect_table(self.csv("id\n1\n"), ["missing"])

    def test_dates_and_whitespace(self):
        frame = self.csv("day,id\n29-02-2024,1\n29-02-2025,2\n ,3\n")
        result = inspect_table(frame, dates=["day"], date_format="%d-%m-%Y")
        self.assertEqual(result["invalid_dates"]["day"], 1)
        self.assertEqual(result["blank_cells"], 1)

    def test_named_sheet(self):
        path = self.path.with_suffix(".xlsx")
        with pd.ExcelWriter(path, engine="openpyxl") as writer:
            pd.DataFrame({"id": [1]}).to_excel(writer, sheet_name="First", index=False)
            pd.DataFrame({"id": ["01", "02", "01"]}).to_excel(writer, sheet_name="Orders", index=False)
        self.assertEqual(inspect_table(load_table(path, "Orders"), ["id"])["duplicate_keys"], 1)

    def test_excel_date_cells(self):
        path = self.path.with_suffix(".xlsx")
        pd.DataFrame({"day": [pd.Timestamp("2024-02-29"), "bad"]}).to_excel(
            path, index=False, engine="openpyxl"
        )
        result = inspect_table(load_table(path), dates=["day"])
        self.assertEqual(result["invalid_dates"]["day"], 1)

    def test_output_does_not_overwrite_or_include_values(self):
        self.csv("item\nPRIVATE_EXAMPLE\n")
        output = self.path.with_suffix(".json")
        with patch("sys.argv", ["checker.py", str(self.path), "--output", str(output)]):
            with redirect_stdout(io.StringIO()):
                main()
            original = output.read_text(encoding="utf-8")
            self.assertEqual(json.loads(original)["rows"], 1)
            self.assertNotIn("PRIVATE_EXAMPLE", original)
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main()
            self.assertEqual(output.read_text(encoding="utf-8"), original)


if __name__ == "__main__":
    unittest.main()
