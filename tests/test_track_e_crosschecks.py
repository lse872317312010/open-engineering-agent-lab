"""Fast checks for the E sibling. No external ZIP, Git history or Lean needed."""
import copy
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from benchmarks.paper_inventory import COMMANDS
from experiments.track_e_crosschecks import __main__ as cli
from experiments.track_e_crosschecks import archive as a
from experiments.track_e_crosschecks import archive_audit as audit


class Crosschecks(unittest.TestCase):
    def setUp(self):
        self.meta = a.locked()
        self.rows = self.meta["by_doi"]

    def test_inventory_and_failure_labels(self):
        self.assertEqual(set(self.rows), {d for d, v in COMMANDS.items() if v[0] == "track_e e"})
        self.assertEqual(len([p for p in a.inputs() if p.endswith(a.SUFFIXES)]), 38)
        expected = {"zhang": ("current_ip", "tracking_failure"),
                    "liu": ("overload_modified", "tracking_failure"),
                    "wang": ("fig6_100", "observer_guard"),
                    "kahsay": ("drawn", "observer_bias")}
        for row in self.rows.values():
            name = row["name"]
            run, status = expected[name]
            cases = row["synthetic"]["outcomes"]
            self.assertEqual(len(cases), audit.N_CASES[name])
            self.assertEqual(cases[run], status)
            self.assertFalse(row["author_reproduction"] or row["hardware_experiment"])
            self.assertEqual(row["scientific_acceptance"], "not_evaluated")
            self.assertTrue((cli.ROOT / row["synthetic"]["cli"]).is_file())

    def test_mirror_including_patch_context(self):
        self.assertEqual(audit.digest(a.original_bytes("liu/feedback.patch")),
                         "f2c70fe1f1360e5293e0b67f110fc0283dd920ec1043111a432ba0d58593fe73")
        self.assertEqual(audit.digest(a.original_bytes("wang/wang_figures.py")),
                         "23b253e7f80e225bec1d9aded9142e97868b87346978967a21f0d2b5710d12bb")
        with tempfile.TemporaryDirectory() as tmp:
            folder = shutil.copytree(a.SOURCE, Path(tmp) / "mirror",
                                     ignore=shutil.ignore_patterns(".ruff_cache"))
            with patch.object(a, "SOURCE", folder):
                a.locked()
                for rel in ("zhang/sampled.py", "liu/Speed.lean", "liu/restart.patch",
                            "wang/shadow.py"):
                    p = folder / rel
                    with self.subTest(rel=rel), self.assertRaisesRegex(ValueError, "source"):
                        with p.open("ab") as f:
                            f.write(b"# changed")
                        a.locked()
                    if (a.HERE / "source" / rel).is_file():
                        shutil.copyfile(a.HERE / "source" / rel, p)
                    else:
                        p.unlink()
                a.locked()

    @unittest.skipUnless(shutil.which("ruff"), "development Ruff dependency")
    def test_nested_ruff_cache_and_impostors(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            src = root / a.SOURCE.relative_to(cli.ROOT)
            shutil.copytree(a.SOURCE, src, ignore=shutil.ignore_patterns(".ruff_cache"))
            shutil.copyfile(cli.ROOT / "pyproject.toml", root / "pyproject.toml")
            env = {k: v for k, v in os.environ.items() if not k.startswith("RUFF_")}
            subprocess.run(["ruff", "check", "--select", "F", src], cwd=root, env=env,
                           check=True, capture_output=True)
            with patch.object(a, "SOURCE", src):
                self.assertEqual(a.locked(), self.meta)
                cache = src / "liu/.ruff_cache"
                entry = next(cache.glob("*/*"))
                for path in (cache / "shadow.py", cache / "unknown", entry.with_name("123"),
                             entry.with_name("shadow.lean"), src / "extra.py"):
                    with self.subTest(path=path), self.assertRaisesRegex(ValueError, "source"):
                        path.write_bytes(b"print('not a Ruff cache')")
                        a.locked()
                    path.unlink()
                impostor = entry.with_name("123")
                impostor.write_bytes(entry.read_bytes()[:-4])
                with self.assertRaisesRegex(ValueError, "source"):
                    a.locked()
                impostor.unlink()
                key = entry.with_name("456")
                key.symlink_to(entry)
                with self.assertRaisesRegex(ValueError, "linked"):
                    a.locked()
                key.unlink()
                (cache / "CACHEDIR.TAG").unlink()
                with self.assertRaisesRegex(ValueError, "source"):
                    a.locked()
                (cache / "CACHEDIR.TAG").write_bytes(b"fake")
                with self.assertRaisesRegex(ValueError, "source"):
                    a.locked()

    def test_doi_scope_and_failure_protection(self):
        papers = {}
        for doi, row in self.rows.items():
            r = row["synthetic"]
            runs = {k: {"limit_outcome": v} for k, v in r["outcomes"].items()}
            papers[doi] = dict(row, **r, doi=doi, source=row["url"], runs=runs,
                               execution="synthetic_sampled_closed_loop", paper_figure_claims=[])
        index = dict(main=audit.PIN, papers=papers)
        a.bind(index, self.meta, a.CLOSED)
        first, second = list(papers)[:2]
        for bad in (dict(doi=second), dict(author_reproduction=True),
                    dict(hardware_experiment=True),
                    dict(scientific_acceptance="passed"), dict(paper_figure_claims=["Fig. 1"]),
                    dict(runs={}), dict(report=papers[second]["report"])):
            other = copy.deepcopy(index)
            other["papers"][first].update(bad)
            with self.subTest(change=bad), self.assertRaises(ValueError):
                a.bind(other, self.meta, a.CLOSED)
        del papers[first]
        with self.assertRaisesRegex(ValueError, "paper set"):
            a.bind(index, self.meta, a.CLOSED)

    @unittest.skipIf(sys.version_info < (3, 11), "external ZIP verifier requires Python 3.11")
    def test_untrusted_zip_is_rejected_before_parsing(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "fake.zip"
            file.write_bytes(b"not the original archive")
            with self.assertRaisesRegex(ValueError, "external SHA"):
                with a.checked_zip(file, self.meta, a.CROSS):
                    self.fail("untrusted archive opened")

    def test_exact_prefix_includes_header_clock_and_length(self):
        path = "kahsay/selected.csv"
        payload = b"time_s,a\n0,1\n"
        spec = dict(rows=1, sha256=audit.digest(payload))
        data = {"csv_prefixes": {path: spec}}
        with zipfile.ZipFile(io.BytesIO(), "w") as z:
            z.writestr(a.CROSS + "/" + path, payload + b"1,2\n")
            self.assertEqual(a.compare(z, "kahsay", data)["exact_rows"], 1)
            for wrong in (b"time_ms,a\n0,1\n", b"time_s,a\n1,1\n", b"time_s,a\n0,2\n"):
                spec["sha256"] = audit.digest(wrong)
                with self.assertRaisesRegex(ValueError, "CSV prefix"):
                    a.compare(z, "kahsay", data)
            spec.update(rows=3, sha256=audit.digest(payload + b"1,2\n"))
            with self.assertRaisesRegex(ValueError, "CSV prefix"):
                a.compare(z, "kahsay", data)

    def test_cli_requires_explicit_selection_and_dependencies(self):
        trials = [
            (["replay", "--archive", "file"], "select one"),
            (["replay", "--paper", "liu"], "--archive is required"),
            (["smoke", "--doi", "10.3390/unknown"], "unknown Track E DOI"),
            (["smoke", "--paper", "kahsay"], "SciPy"),
            (["smoke", "--paper", "wang"], "Pillow"),
            (["preflight", "--lean"], "--lean is for smoke"),
        ]
        for args, text in trials:
            with self.subTest(args=args), patch.object(sys, "argv", ["E", *args]), \
                    patch.object(cli, "ready", return_value=({}, self.meta)), \
                    patch.object(cli, "find_spec", return_value=None), \
                    redirect_stderr(io.StringIO()) as output, self.assertRaises(SystemExit):
                cli.main()
            self.assertIn(text, output.getvalue())

    def test_zhang_analytic_and_delay(self):
        record = cli.sample("zhang", False)
        self.assertEqual(record["doi"], "10.3390/machines13070573")
        for case in record["sample"]["cases"].values():
            self.assertEqual(case["rows"], 181)
            self.assertLess(max(case["max_abs_by_column"].values()), 1e-7)
            self.assertGreater(case["no_delay_gap_rad_s"], .01)

    @unittest.skipUnless(shutil.which("patch"), "GNU patch required")
    def test_liu_averaged_event_and_switched_startup(self):
        record = cli.sample("liu", False)["sample"]
        self.assertEqual(record["separate_startup"]["rows"], 240)
        self.assertGreater(record["separate_startup"]["gate_intervals"], 0)
        self.assertEqual(record["rejected"], ["opposing half impulse", "load sign"])

    @unittest.skipUnless(find_spec("PIL"), "research Pillow dependency")
    def test_wang_clock_and_observer(self):
        record = cli.sample("wang", False)["sample"]
        self.assertEqual(record["mismatched_frame_ticks"], 30)
        self.assertGreater(record["checks"]["negative_wrong_park_a"], .1)
        self.assertEqual(record["balanced_example"][6:9], ["0", "-1", "-1"])

    @unittest.skipUnless(find_spec("PIL") and find_spec("scipy"), "research dependencies")
    def test_kahsay_joint_and_polarity(self):
        record = cli.sample("kahsay", False)["sample"]
        self.assertLess(max(record["max_abs_pu"].values()), 1e-6)
        self.assertGreater(record["reversed_load_gap_pu"], 1.)
