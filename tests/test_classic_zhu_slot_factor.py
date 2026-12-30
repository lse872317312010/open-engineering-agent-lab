import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import classic_zhu_slot_factor as m


class ZhuSlotTest(unittest.TestCase):
    def test_source_tables(self):
        self.assertEqual(m.table_factors(), 25)
        self.assertEqual(m.factor(9, 8), (72, 1))
        self.assertEqual(m.factor(12, 4), (12, 4))

    def test_wrong_source(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "wrong.pdf"
            p.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                m.guard(p)

    def test_core_guard(self):
        m.verify_core()
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for name, _ in m.CORE_PINS:
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((m.ROOT / name).read_bytes())
            m.verify_core(root)
            target = root / m.CORE_PINS[0][0]
            target.write_bytes(target.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "core differs"):
                m.verify_core(root)
            target.unlink()
            target.symlink_to(m.ROOT / m.CORE_PINS[0][0])
            with self.assertRaisesRegex(ValueError, "unlinked reviewed core"):
                m.verify_core(root)
        with (
            patch.object(m, "verify_core", side_effect=ValueError("wrong core")),
            patch.object(m, "source") as src,
        ):
            with self.assertRaisesRegex(ValueError, "wrong core"):
                m.report(Path("/unused.pdf"))
            src.assert_not_called()

    def test_fresh_output_and_failure(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "source.pdf"
            source.write_bytes(b"operator source")
            output = root / "result.json"
            output.write_bytes(b"old")
            alias = root / "alias.json"
            alias.symlink_to(source)
            for path in (source, output, alias):
                with patch.object(m, "report") as report:
                    with self.assertRaises(FileExistsError):
                        m.publish(source, path)
                    report.assert_not_called()
            dangling = root / "dangling.json"
            dangling.symlink_to(root / "absent.json")
            with self.assertRaises(FileExistsError):
                m.publish(source, dangling)
            sibling = root / "subdir"
            sibling.mkdir()
            alias_dir = root / "alias-dir"
            alias_dir.symlink_to(sibling, target_is_directory=True)
            with self.assertRaises(FileExistsError):
                m.publish(source, alias_dir / "fresh.json")
            self.assertFalse((sibling / "fresh.json").exists())
            bad_output = root / "no-result.json"
            with self.assertRaisesRegex(ValueError, "wrong Zhu/Howe PDF"):
                m.publish(source, bad_output)
            self.assertFalse(bad_output.exists())
            self.assertEqual(source.read_bytes(), b"operator source")
            self.assertEqual(output.read_bytes(), b"old")
            fresh = root / "fresh.json"
            with patch.object(m, "report", side_effect=ValueError("source/core failure")):
                with self.assertRaisesRegex(ValueError, "source/core failure"):
                    m.publish(source, fresh)
            self.assertFalse(fresh.exists())
            with patch.object(m, "report", return_value={"ok": True}):
                m.publish(source, fresh)
            self.assertEqual(fresh.read_text(), '{\n  "ok": true\n}\n')
            racing = root / "race.json"
            real_link = os.link

            def competing_link(src, dst):
                Path(dst).write_bytes(b"concurrent")
                real_link(src, dst)

            with (
                patch.object(m, "report", return_value={"ok": True}),
                patch.object(m.os, "link", side_effect=competing_link),
            ):
                with self.assertRaises(FileExistsError):
                    m.publish(source, racing)
            self.assertEqual(racing.read_bytes(), b"concurrent")
            self.assertFalse(list(root.glob(".zhu-slot-*")))

    @unittest.skipUnless(
        os.getenv("OEAL_ZHU_SLOT_PDF") and importlib.util.find_spec("PIL"),
        "exact source and optional raster dependency required",
    )
    def test_actual(self):
        r = m.report(Path(os.environ["OEAL_ZHU_SLOT_PDF"]))
        self.assertEqual(r["compiler_ticks"], 2100)
        self.assertLess(r["compiler_max_difference"], 1e-12)
        for tag, n, wrong in (("source_fig3", 7, 3), ("source_fig5", 12, 1)):
            a = r[tag][1:]
            self.assertEqual(len(a), n)
            self.assertEqual(sum(x["center_inside"] for x in a), n)
            self.assertEqual(sum(x["box_overlap"] for x in a), n)
            self.assertEqual(sum(x["wrong_lcm_center_inside"] for x in a), wrong)
        self.assertFalse(r["hardware_acceptance"])
