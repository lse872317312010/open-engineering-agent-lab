import os
import tempfile
import unittest
from pathlib import Path

from oeal.paper_experiments import catalog
from tools.workbench import paper_mai_mixed_holonomy_evidence as e


class MaiPanel(unittest.TestCase):
    def test_identity_and_missing_result(self):
        row = catalog(doi=e.DOI)["entries"][0]
        for bad, digest in (
            (row, "0" * 64),
            (dict(row, scientific_acceptance="verified"), e.RESULT_SHA),
            (row, e.RESULT_SHA),
        ):
            with self.assertRaises(ValueError):
                e.load_mai_mixed_holonomy_projection("/missing", digest, "/missing", bad)

    @unittest.skipUnless(os.getenv("OEAL_MAI_MIXED_RESULT"), "exact reviewed aggregate required")
    def test_reviewed_result_and_missing_source(self):
        result = Path(os.environ["OEAL_MAI_MIXED_RESULT"])
        raw = result.read_bytes()
        row = catalog(doi=e.DOI)["entries"][0]
        r = e.canonical_result(raw)
        # Formatting only, not a source-verified panel; actual loader below refuses.
        h = e.render_local_mai_mixed_holonomy(r)
        for t in ("540个", "77/270", "53/270", "不是 FEM 误差界", "未完成"):
            self.assertIn(t, h)
        for t in ("<script", "<img", "file://", str(result)):
            self.assertNotIn(t, h)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                e.load_mai_mixed_holonomy_projection(result, e.RESULT_SHA, root, row)
            # Wrong source file identity and linked source root must fail closed.
            (root / "Flux_Toruqe_Maps_Matlab.mat").write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                e.load_mai_mixed_holonomy_projection(result, e.RESULT_SHA, root, row)
            linked = root / "symlink"
            linked.symlink_to(root, target_is_directory=True)
            with self.assertRaises(ValueError):
                e.load_mai_mixed_holonomy_projection(result, e.RESULT_SHA, linked, row)
            wrong = root / "wrong.json"
            mutated = bytearray(raw)
            mutated[len(mutated) // 2] ^= 1
            wrong.write_bytes(mutated)
            with self.assertRaises(ValueError):
                e.load_mai_mixed_holonomy_projection(wrong, e.RESULT_SHA, root, row)
            wrong.unlink()
            wrong.symlink_to(result.absolute())
            with self.assertRaises(ValueError):
                e.load_mai_mixed_holonomy_projection(wrong, e.RESULT_SHA, root, row)
        self.assertEqual(result.read_bytes(), raw)

    @unittest.skipUnless(
        os.getenv("OEAL_MAI_MIXED_RESULT") and os.getenv("OEAL_MAI_SOURCE_ROOT"),
        "exact private original four source files required",
    )
    def test_actual(self):
        result = Path(os.environ["OEAL_MAI_MIXED_RESULT"])
        root = Path(os.environ["OEAL_MAI_SOURCE_ROOT"])
        args = result, e.RESULT_SHA, root, catalog(doi=e.DOI)["entries"][0]
        h = e.render_local_mai_mixed_holonomy(e.load_mai_mixed_holonomy_projection(*args))
        self.assertEqual(
            h, e.render_local_mai_mixed_holonomy(e.load_mai_mixed_holonomy_projection(*args))
        )
        self.assertIn("77/270", h)
        self.assertIn("53/270", h)
        self.assertNotIn(str(root), h)
