import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1] / "benchmarks"
sys.path.insert(0, str(ROOT))
from p9_motulator_fig13 import execute, signal_at, source_digest  # noqa: E402


def test_time_mapping_uses_right_limit_and_published_vertex_edges():
    x = [0, 0.1, 0.1, 0.2]
    y = [0, 1, 3, 5]
    t = [0.05, 0.1, 0.15]
    np.testing.assert_allclose(signal_at(x, y, t), [0.5, 3, 4])
    np.testing.assert_allclose(signal_at(x, y, t, hold=True), [0, 3, 3])
    with pytest.raises(ValueError, match="coordinates"):
        signal_at(x, y, [-0.01])


def test_reference_and_bases_are_tied_to_paper_figure():
    recipe = json.loads((ROOT / "p9-motulator-fig13.json").read_bytes())
    raw = (ROOT / recipe["reference"]["path"]).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == recipe["reference"]["sha256"]
    r = json.loads(raw)
    assert (r["figure"], r["pdf_page"], r["pdf_sha256"]) == (13, 8, recipe["paper"]["pdf_sha256"])
    assert recipe["schedule"]["load_step_nm"] == recipe["nominal"]["tau_nom"]


def test_unverified_upstream_rejected_before_import(tmp_path):
    (tmp_path / "motulator").mkdir()
    (tmp_path / "motulator/__init__.py").write_text("raise RuntimeError('unexpected import')")
    (tmp_path / "LICENSE").write_text("synthetic")
    example = "examples/vector/plot_vector_ctrl_im_2kw.py"
    (tmp_path / example).parent.mkdir(parents=True)
    (tmp_path / example).write_text("# stub")
    before = source_digest(tmp_path, example)
    (tmp_path / "motulator/extra.py").write_text("")
    assert source_digest(tmp_path, example) != before
    with pytest.raises(ValueError, match="source digest"):
        execute(ROOT / "p9-motulator-fig13.json", tmp_path, tmp_path / "out")
    assert not (tmp_path / "out").exists()
