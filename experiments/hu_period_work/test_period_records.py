"""Tampering, interruption and archive checks using native files when available."""

import copy
import shutil
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from period_records import (
    RAW,
    arrays,
    audit_post,
    check_fem,
    manifest,
    parse_log,
    query,
    read_point,
    reprocess,
    solution_bytes,
)
from period_scope import ENGINE, HERE, digest, dump, models, read
from scan_period import measure


class NativeFixtures(unittest.TestCase):
    def test_exact_pins_and_circuit_queries(self):
        self.assertEqual([digest(b) for b in models().values()], ENGINE["grids"])
        self.assertIn(b'"bc_ag2",10,22.5)', query(0))
        self.assertIn(b'"bc_ag2",10,112.5)', query(360))
        self.assertEqual(query(1).count(b",1,0)"), 3)
        self.assertIn(b'mo_gapintegral("bc_ag2",2)', query(1))

    def test_reject_wrong_postprocessor_before_running(self):
        with self.assertRaisesRegex(ValueError, "unregistered postprocessor"):
            reprocess(HERE / "models.zip", 0, b"", b"", {})

    def test_solver_reports_reject_excitation_and_errors(self):
        good = b"NOLOAD 0 0 0 -20 10 80 9 1 19715\n"
        p = parse_log(good, 0, post=True)
        self.assertEqual((p["stress_nm"], p["gap_nm"], p["domain_j"]), (-1, 0.5, 4))
        for raw in (
            good * 2,
            good + b"solver error\n",
            good.replace(b"0 0 0", b"1 0 0"),
            good.replace(b"9 1 ", b"9 0.05 "),
            good.replace(b"80", b"nan"),
            good.replace(b"19715", b"42371"),
        ):
            with self.assertRaises(ValueError):
                parse_log(raw, 0, post=True)
        with self.assertRaisesRegex(ValueError, "iteration"):
            parse_log(good, 0)

    def test_resume_rejects_mutated_checkpoint(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / "points/g0-002"
            folder.mkdir(parents=True)
            for k in RAW:
                (folder / k).write_bytes(k.encode())
            obj = dict(index=2, grid=0, key="g0-002", files={k: digest(k.encode()) for k in RAW})
            (folder / "row.json").write_bytes(dump(obj))
            (folder / RAW[0]).write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "changed checkpoint"):
                measure((0, 2), solvers=None, model=None, solver=None, out=Path(temp), keep=False)


ARCHIVE = HERE / "evidence"


@unittest.skipUnless(
    (ARCHIVE / "grid0.zip").is_file(), "download the registered archive for native mutation tests"
)
class NativeMutations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h = read(ARCHIVE / "manifest.json")
        cls.r = cls.h["rows"][0]
        with ZipFile(ARCHIVE / "grid0.zip") as z:
            cls.files = {k: z.read("g0-000/" + k) for k in RAW}
        cls.row = read_point(cls.r, 0, 0, cls.files, False)

    def test_reject_shifted_material_and_angular_reference(self):
        fem = self.files["trial.fem"]
        for a, b in [
            (b"<innerangle> = 22.5", b"<innerangle> = 22.75"),
            (b"<Mu_x> = 2500", b"<Mu_x> = 2000"),
            (b"[Depth]       =  1", b"[Depth]       =  0.05"),
        ]:
            with self.assertRaises(ValueError):
                check_fem(fem.replace(a, b), 0, 0)

    def test_reported_torque_mismatch_rejected(self):
        obj = copy.deepcopy(self.r)
        obj["observation"]["stress_mnm"] *= -1
        with self.assertRaisesRegex(ValueError, "reconstructed stress_mnm"):
            read_point(obj, 0, 0, self.files, False)
        bad = dict(self.files)
        bad["query.lua"] = query(1)
        obj["files"]["query.lua"] = digest(bad["query.lua"])
        with self.assertRaisesRegex(ValueError, "P7 query"):
            read_point(obj, 0, 0, bad, False)

    def test_solver_output_cannot_hide_an_iteration_or_an_error(self):
        raw = self.files["last-solver.log"]
        for log in (
            raw.replace(b"Iteration(0)", b"Iteration(2)"),
            raw + b"Failed to solve\n",
            raw.replace(b"NOLOAD", b"OTHER"),
        ):
            with self.assertRaises(ValueError):
                parse_log(log, 0)

    def test_ans_binding_and_evidence_digest(self):
        path = ARCHIVE / "answers/g0-000.ans.gz"
        a = solution_bytes(path, self.r)
        with self.assertRaisesRegex(ValueError, "saved ANS mismatch"):
            solution_bytes(path, dict(self.r, answer_sha256="0" * 64))
        x = self.row
        with self.assertRaisesRegex(ValueError, "another FEM"):
            arrays(a, b"", x["nodes"], x["elements"])
        with self.assertRaisesRegex(ValueError, "mesh counts"):
            arrays(a, self.files["trial.fem"], x["nodes"] + 1, x["elements"])

    def test_missing_final_angle_or_duplicated_endpoint_is_fatal(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            data = self.h["rows"]
            for seq in (data[:-1], data[:-1] + [data[1]]):
                (p / "manifest.json").write_bytes(dump(dict(self.h, rows=seq)))
                with self.assertRaisesRegex(ValueError, "every registered angle"):
                    manifest(p, self.h["local"])

    def test_replay_requires_complete_reprocessed_signals(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            for ext in ("lua", "log"):
                name = "g0-000." + ext
                shutil.copyfile(ARCHIVE / "post" / name, p / name)
            audit_post(p, [self.row])
            with self.assertRaisesRegex(ValueError, "postprocessor output"):
                audit_post(p, [dict(self.row, stress_nm=1)])
            (p / "g0-000.lua").write_bytes(query(0))
            with self.assertRaisesRegex(ValueError, "postprocessor script"):
                audit_post(p, [self.row])
