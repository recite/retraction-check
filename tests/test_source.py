import csv
import io
import json
import unittest
from pathlib import Path

from build_site import FIELDS, read_notices


class DataChecks(unittest.TestCase):
    def test_every_source_notice_survives(self):
        data = json.loads(Path("build/site/notices.json").read_text())
        revision = data["source"]["revision"]
        with Path(f"build/{revision}.csv").open(encoding="utf-8-sig", newline="") as f:
            expected = {
                r["Record ID"]: r["RetractionNature"] for r in csv.DictReader(f)
            }
        self.assertGreater(len(expected), 70000)
        published = [
            dict(zip(data["columns"], r, strict=True)) for r in data["records"]
        ]
        self.assertEqual(
            {r["record_id"]: r["notice_type"] for r in published}, expected
        )
        self.assertEqual(len(published), len(expected))
        nature = next(r for r in published if r["record_id"] == "2081")
        self.assertEqual(nature["article_doi"], "10.1038/nature12968")
        self.assertEqual(nature["notice_doi"], "10.1038/nature13598")
        self.assertEqual(nature["notice_date"], "2014-07-02")

    def test_incomplete_and_changed_source_fail(self):
        record = dict.fromkeys(FIELDS, "")
        record.update(
            {
                "Record ID": "27",
                "Title": "A title",
                "RetractionNature": "Correction",
                "RetractionDate": "1/5/2020 0:00",
            }
        )
        for rows in ([], [record, record], [record | {"RetractionNature": "Unknown"}]):
            with self.subTest(rows=rows):
                stream = io.StringIO()
                writer = csv.DictWriter(stream, fieldnames=sorted(FIELDS))
                writer.writeheader()
                writer.writerows(rows)
                stream.seek(0)
                with self.assertRaises(ValueError):
                    read_notices(stream)
        with self.assertRaisesRegex(ValueError, "columns"):
            read_notices(io.StringIO("Title\nExample\n"))
