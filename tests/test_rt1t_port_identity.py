"""Port identity must survive same-axis, same-unit, same-epoch ambiguity."""

import copy
import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmarks import paper_replay_evidence as archive
from benchmarks import rt1t_port_identity as rt
from oeal.ir import document_hash
from oeal.model_view import _node, _signal


def memory_witness():
    """Equivalent shape to publish for no-files unit checks only."""
    settings, raw = rt.paired_streams()
    streams, nodes, signals = {}, [], []
    for name, value in raw.items():
        streams[name] = {k: v for k, v in value.items() if k != "samples"} | {
            "csv": f"streams/{name}.csv",
            "csv_sha256": "0" * 64,  # no CSV in this unit fixture
            "rows": rt.N,
            "raw_sha256": document_hash(value),
        }
        keys = []
        nodes.append(_node(name, None, name, streams[name]["csv"], rt.SEMANTICS, [], keys))
        for col, unit in zip(value["columns"], value["units"], strict=True):
            key = name + "." + col
            keys.append(key)
            signals.append(
                _signal(key, name, col, unit, rt.SEMANTICS) | {"column": col, "run": name}
            )
    evidence = dict(
        doi=rt.DOI,
        evidence_level="model_simulated",
        scientific_acceptance="not_evaluated",
        closed_loop_admission="blocked",
        full_paper_admission="blocked",
        blockers=rt.BLOCKERS,
        settings=settings,
        checks=rt.CHECKS,
        runs={},
        models={},
        streams=streams,
    )
    evidence["ledger_object_sha256"] = document_hash(evidence)
    view = dict(
        ledger_object_sha256=evidence["ledger_object_sha256"],
        nodes=nodes,
        signals=signals,
        settings=settings,
        models={},
        experiment={
            k: evidence[k]
            for k in (
                "streams",
                "runs",
                "checks",
                "blockers",
                "scientific_acceptance",
                "closed_loop_admission",
            )
        },
    )
    return evidence, view, raw


class RT1TPureTests(unittest.TestCase):
    def test_actual_numeric_rank_and_pair(self):
        settings, raw = rt.paired_streams()
        self.assertEqual(settings["source_sha256"], rt.SOURCE_SHA256)
        self.assertIsNone(settings["source_pdf_binary_sha256"])
        result = rt.numerical_check(raw)
        self.assertEqual(result["upstream_max_difference_nm"], 0)
        self.assertAlmostEqual(result["downstream_max_difference_nm"], 0.259819, places=6)
        self.assertEqual(result["coefficient_rank"], 2)
        self.assertAlmostEqual(result["friction_midpoint_mean_rms_peak_nm"][0], 0.418024, places=6)
        self.assertLess(result["friction_max_reference_error_nm"], 1e-7)
        self.assertEqual(result["hardware_acceptance"], "not_evaluated")

    def test_same_unit_epoch_cannot_substitute_plane(self):
        evidence, view, raw = memory_witness()
        before, after = (
            rt.select_plane(
                evidence,
                view,
                raw,
                case="bearing_only",
                plane=plane,
                signal_id=f"bearing_only.{plane}_nm",
            )
            for plane in (rt.BEFORE, rt.AFTER)
        )
        self.assertEqual(before["unit"], after["unit"])
        self.assertEqual(before["epoch"], after["epoch"])
        self.assertNotEqual(before["id"], after["id"])
        with self.assertRaisesRegex(ValueError, "requested sensing plane"):
            rt.select_plane(
                evidence, view, raw, case="bearing_only", plane=rt.AFTER, signal_id=before["id"]
            )
        with self.assertRaisesRegex(ValueError, "requested sensing plane"):
            rt.select_plane(
                evidence,
                view,
                raw,
                case="split_resistance",
                plane=rt.BEFORE,
                signal_id=before["id"],
            )

    def test_mutated_view_or_evidence_rejected(self):
        evidence, view, raw = memory_witness()
        for mode in ("column", "run", "source", "raw", "forged_check"):
            with self.subTest(mode=mode):
                e, v, r = copy.deepcopy((evidence, view, raw))
                if mode == "column":
                    next(x for x in v["signals"] if x["id"] == f"bearing_only.{rt.AFTER}_nm")[
                        "column"
                    ] = rt.BEFORE + "_nm"
                elif mode == "run":
                    next(x for x in v["signals"] if x["id"] == f"bearing_only.{rt.AFTER}_nm")[
                        "run"
                    ] = "split_resistance"
                elif mode == "source":
                    e["settings"]["planes"][rt.AFTER]["column"] = rt.BEFORE + "_nm"
                    e["ledger_object_sha256"] = document_hash(
                        {k: val for k, val in e.items() if k != "ledger_object_sha256"}
                    )
                    v["ledger_object_sha256"] = e["ledger_object_sha256"]
                elif mode == "forged_check":
                    e["checks"] = {"conditional_identity": True, "hardware_passed": True}
                    e["ledger_object_sha256"] = document_hash(
                        {k: val for k, val in e.items() if k != "ledger_object_sha256"}
                    )
                    v["ledger_object_sha256"] = e["ledger_object_sha256"]
                    v["experiment"]["checks"] = e["checks"]
                else:
                    r["bearing_only"]["samples"][0][7] = r["bearing_only"]["samples"][0][6]
                with self.assertRaises(ValueError):
                    rt.validate_projection(e, v, r)


class RT1TArchiveTests(unittest.TestCase):
    def test_actual_publisher_and_read_only_verify(self):
        settings, raw = rt.paired_streams()
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifests = {
                case: archive.archive_stream(
                    root, case, " ".join(value["columns"]), value["samples"], rt.SEMANTICS
                )
                for case, value in raw.items()
            }
            with redirect_stdout(io.StringIO()):
                code = archive.publish(
                    root,
                    rt.__file__,
                    rt.DOI,
                    {},
                    manifests,
                    settings,
                    rt.BLOCKERS,
                    {"conditional_identity": rt.numerical_check(raw)["upstream_exact_equal"]},
                )
            self.assertEqual(code, 0)
            evidence, view, reconstructed = rt.verify_bundle(root)
            self.assertEqual(len(view["signals"]), 2 * len(rt.COLUMNS))
            self.assertEqual(reconstructed, raw)
            e = rt.select_plane(
                evidence,
                view,
                reconstructed,
                case="split_resistance",
                plane=rt.AFTER,
                signal_id=f"split_resistance.{rt.AFTER}_nm",
            )
            self.assertEqual(e["column"], rt.AFTER + "_nm")
            self.assertEqual(evidence["closed_loop_admission"], "blocked")
            self.assertEqual(evidence["full_paper_admission"], "blocked")
            # A same-unit column rewrite without changing the ledger is not accepted.
            altered = copy.deepcopy(view)
            next(s for s in altered["signals"] if s["id"] == e["id"])["column"] = rt.BEFORE + "_nm"
            with self.assertRaisesRegex(ValueError, "altered physical-port view binding"):
                rt.validate_projection(evidence, altered, reconstructed)
            path = root / "streams" / "split_resistance.csv"
            path.write_bytes(path.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "changed raw stream CSV"):
                rt.verify_bundle(root)


if __name__ == "__main__":
    unittest.main()
