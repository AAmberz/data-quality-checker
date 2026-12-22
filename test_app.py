import io
import unittest
from pathlib import Path
from zipfile import BadZipFile

import pandas as pd
from streamlit.testing.v1 import AppTest

from app import read_upload, worksheet_names
from checker import inspect_table


class InterfaceChecks(unittest.TestCase):
    def test_sample_and_controls(self):
        app = AppTest.from_file(str(Path(__file__).with_name("app.py")), default_timeout=30).run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        self.assertEqual([m.value for m in app.metric], ["6", "4", "4", "1"])
        self.assertEqual(app.dataframe[0].value.loc[1, "Invalid dates"], 1)
        self.assertEqual(len(app.get("download_button")), 1)
        app.checkbox[0].check().run()
        self.assertEqual(len(app.dataframe[1].value), 6)
        app.multiselect[1].set_value([]).run()
        self.assertTrue(app.selectbox[0].disabled)
        self.assertTrue(app.dataframe[0].value["Invalid dates"].isna().all())
        app.radio[0].set_value("Upload a file").run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.metric), 0)
        self.assertEqual(len(app.get("file_uploader")), 1)

    def test_csv_upload(self):
        frame = read_upload(b"id,day\n001,31/01/2026\n001,31/02/2026\n", ".csv")
        report = inspect_table(frame, ["id"], ["day"], "%d/%m/%Y")
        self.assertEqual(frame.iloc[0, 0], "001")
        self.assertEqual(report["duplicate_keys"], 1)
        self.assertEqual(report["invalid_dates"]["day"], 1)

    def test_excel_upload(self):
        stream = io.BytesIO()
        with pd.ExcelWriter(stream, engine="openpyxl") as writer:
            for sheet, ids in [("First", [1]), ("Second", [2, 2])]:
                pd.DataFrame({"id": ids}).to_excel(writer, sheet_name=sheet, index=False)
        content = stream.getvalue()
        self.assertEqual(worksheet_names(content), ["First", "Second"])
        self.assertEqual(inspect_table(read_upload(content, ".xlsx", "Second"))["duplicate_rows"], 1)

    def test_unsupported_or_invalid_upload(self):
        with self.assertRaises(ValueError):
            read_upload(b"bad", ".txt")
        with self.assertRaises(BadZipFile):
            worksheet_names(b"bad")
        with self.assertRaisesRegex(ValueError, "Record 2"):
            read_upload(b"a,b\n1\n", ".csv")


if __name__ == "__main__":
    unittest.main()
