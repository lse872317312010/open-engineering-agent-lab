"""Historical Gier projection without simulator or optional numerical packages."""

import csv
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.workbench import paper_gier_evidence as g


def catalog():
    return next(
        r
        for r in json.loads((g.ROOT / "src/oeal/data/paper-experiments.json").read_text())[
            "entries"
        ]
        if r["doi"] == g.DOI
    )


def synthetic_rows():
    # Parser exercise only. Never passed to archive loader or published.
    return [[q, n, *([0.0] * (len(g.COLS) - 2))] for q in range(1, 5) for n in range(7, 528)]


def encode(rows):
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(g.COLS)
    writer.writerows(rows)
    return output.getvalue().encode()


class TestGierArchiveProjection(unittest.TestCase):
    def test_wrong_catalog_before_archive(self):
        for changes in (
            {"doi": "10.0000/not-gier"},
            {"input_policy": "bundled"},
            {"scientific_acceptance": "passed"},
        ):
            row = {**catalog(), **changes}
            with (
                self.subTest(changes=changes),
                patch.object(
                    g, "_archive", side_effect=AssertionError("unexpected archive access")
                ),
                self.assertRaises(ValueError),
            ):
                g.load_gier_projection("unused.zip", row)

    def test_wrong_archive_before_zip_parsing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "wrong.zip"
            path.write_bytes(b"x" * g.ARCHIVE_SIZE)
            with patch.object(g.zipfile, "ZipFile", side_effect=AssertionError("not allowed")):
                with self.assertRaisesRegex(ValueError, "digest"):
                    g.load_gier_projection(path, catalog())

    def test_independent_columns_and_row_identity(self):
        rows = synthetic_rows()
        groups, _ = g._parse_csv(encode(rows))
        self.assertEqual([len(v) for v in groups.values()], [521] * 4)
        del rows[-1]
        with self.assertRaisesRegex(ValueError, "coverage"):
            g._parse_csv(encode(rows))
        rows = synthetic_rows()
        rows[1][1] = rows[0][1]
        with self.assertRaisesRegex(ValueError, "identity/order"):
            g._parse_csv(encode(rows))

    def test_independent_numeric_negatives(self):
        rows = synthetic_rows()
        rows[0][4] = "nan"
        with self.assertRaisesRegex(ValueError, "Nonfinite"):
            g._parse_csv(encode(rows))
        rows = synthetic_rows()
        rows[0][10] = 1.0  # inconsistent torque delta
        with self.assertRaisesRegex(ValueError, "identity mismatch"):
            g._parse_csv(encode(rows))
        rows = synthetic_rows()
        rows[0][2] = 2.0  # drift in mOhm
        rows[0][3] = 1.0  # sensitivity Nm/mOhm; deltas should have magnitude=1Nm
        with self.assertRaisesRegex(ValueError, "identity mismatch"):
            g._parse_csv(encode(rows))
        with self.assertRaises(ValueError):
            g._json(b'{"a":1e999}')
        with self.assertRaises(ValueError):
            g._json(b'{"a":1,"a":2}')

    def test_exact_historical_archive_if_available(self):
        archive = os.getenv("OEAL_GIER_EQ13_ARCHIVE")
        if not archive:
            self.skipTest("Operator-supplied sealed Gier evidence archive not configured")
        row = catalog()
        p = g.load_gier_projection(archive, row)
        self.assertEqual(p["groups"]["0"]["rows"], 2084)
        self.assertEqual(p["groups"]["0"]["two_sided_better_abs_rows"]["before_only"], 1424)
        self.assertEqual(p["post_not_above_pre_count"], 10)
        self.assertAlmostEqual(p["squared_error_change_nm2"]["net"], 163.36441843568247)
        self.assertLess(
            p["independent_aggregate_checks"]["max_half_drift_sensitivity_residual_nm"], 1e-10
        )
        html = g.render_gier_panel(p)
        self.assertEqual(html, g.render_gier_panel(g.load_gier_projection(archive, row)))
        self.assertIn("2084", html)
        self.assertIn("1424", html)
        self.assertIn("660", html)
        self.assertIn("163.364", html)
        self.assertIn(g.ARCHIVE_SHA, html)
        self.assertNotIn(str(Path(archive).resolve()), html)
        self.assertNotIn("sheet_row", html)
        self.assertNotIn("0.13702827005108748", html)
        self.assertNotIn("<script", html)
        self.assertNotIn("evidence/derived-errors.csv", html)
        self.assertEqual(p["scientific_acceptance"], "not_evaluated")
        self.assertEqual(p["hardware_acceptance"], "not_evaluated")

    def test_untrusted_projection_rejected(self):
        with self.assertRaises(ValueError):
            g.render_gier_panel(
                {
                    "schema": g.SCHEMA,
                    "doi": g.DOI,
                    "archive_sha256": g.ARCHIVE_SHA,
                    "scientific_acceptance": "accepted",
                }
            )


if __name__ == "__main__":
    unittest.main()
