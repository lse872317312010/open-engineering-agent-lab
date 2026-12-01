"""Compare the original motulator plot artists for Algorithm 3 with the Fig. 13 run."""

import argparse
import hashlib
import json
import runpy
import sys
from pathlib import Path
from unittest.mock import patch

import matplotlib
import numpy as np
from p9_figure13_reference import extract
from p9_motulator_fig13 import source_digest

EXAMPLE = "examples/vector/plot_vector_ctrl_im_2kw.py"
SOURCE_SHA = "7c92131c42e8817024e251198b470c610d0c79ad93deb660df127230d340dcd1"
REF_SHA = "f3a5831843a420f7e9dcbb3e1d1bdb630ebb66d7838efed4ebfbc3355555c222"
DEFAULT_REF = Path(__file__).with_name("assets") / "p9-fig13-reference.json"
ARTISTS = (
    ("speed", 0, 1),
    ("torque", 1, 1),
    ("id", 2, 0),
    ("iq", 2, 1),
    ("voltage", 3, 0),
    ("flux", 4, 0),
)
METHOD = (
    "Upstream v0.1.4 example with only plant instantiated by Algorithm 3, "
    "original mt.plot artists. "
    "Right limit at repeated timestamps, monotone switch edges rounded to 1e-12 s. "
    "1500 timestamps from 0 through 1.499 s inclusive."
)


def verify(upstream, result, reference):
    if source_digest(upstream, EXAMPLE) != SOURCE_SHA:
        raise ValueError("source digest differs from the pinned motulator v0.1.4 example and model")
    sys.path.insert(0, str(upstream.resolve()))
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import motulator as mt

    if Path(mt.__file__).resolve().parent != (upstream / "motulator").resolve():
        raise ValueError("a different motulator version is loaded")

    # The stock example selects inverse-Gamma parameters. Instantiate the alternative
    # Gamma machine explicitly printed in Algorithm 3, retaining the upstream plotter.
    gamma_machine = mt.InductionMotor(R_s=3.7, R_r=2.5, L_ell=0.023, L_s=0.245, n_p=2)
    with patch.object(mt, "InductionMotorInvGamma", return_value=gamma_machine) as plant:
        runpy.run_path(str(upstream / EXAMPLE), run_name="__main__")
        plant.assert_called_once_with(R_s=3.7, R_R=2.1, L_sgm=0.021, L_M=0.224, n_p=2)

    axes = plt.gcf().axes
    metrics = []
    times = np.arange(1500) / 1000
    try:
        for c, ref, (key, axis, index) in zip(
            result["channels"], reference["channels"], ARTISTS, strict=True
        ):
            if c["key"] != key or ref["key"] != key:
                raise ValueError("unexpected channel identity")
            np.testing.assert_allclose(c["time_s"], times, atol=1e-12, rtol=0)
            right = axes[axis].lines[index]
            expected_style = "steps-post" if key in ("id", "iq", "voltage") else "default"
            if right.get_drawstyle() != expected_style:
                raise ValueError(f"unexpected drawstyle in upstream {key} artist")
            stamps, values = right.get_path().vertices.T
            predicted = np.interp(times, np.round(stamps, 12), values)
            paper = np.interp(times, ref["time_s"], ref["values_pu"])
            np.testing.assert_allclose(c["simulated"], predicted, rtol=0, atol=1e-9)
            np.testing.assert_allclose(c["reference_pu"], paper, rtol=0, atol=1e-9)
            delta = predicted - paper
            rms = float(np.mean(delta**2) ** 0.5)
            peak = float(abs(delta).max())
            np.testing.assert_allclose([c["rmse"], c["max_abs"]], [rms, peak], rtol=0, atol=1e-9)
            metrics.append(
                dict(
                    key=key,
                    rmse_pu=rms,
                    max_abs_pu=peak,
                    time_of_max_s=times[np.argmax(abs(delta))],
                    max_model_mismatch_pu=abs(predicted - c["simulated"]).max(),
                    max_paper_interpolation_mismatch_pu=abs(paper - c["reference_pu"]).max(),
                )
            )
    finally:
        plt.close(axes[0].figure)
    return dict(schema="oeal.p9-fig13.alg3-audit.v1", method=METHOD, metrics=metrics)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--upstream", type=Path, required=True, help="pinned motulator v0.1.4 tree")
    cli.add_argument("--results", type=Path, required=True, help="pilot.json or its directory")
    ref = cli.add_mutually_exclusive_group()
    ref.add_argument(
        "--paper", type=Path, help="Aalto PDF edition; requires PyMuPDF for extraction"
    )
    ref.add_argument(
        "--reference", type=Path, default=DEFAULT_REF, help="shipped PDF vector reference JSON"
    )
    cli.add_argument("--output", type=Path, required=True)
    a = cli.parse_args()
    if a.paper:
        reference = extract(a.paper)
    else:
        raw = a.reference.read_bytes()
        if hashlib.sha256(raw).hexdigest() != REF_SHA:
            raise ValueError("unexpected reference digest")
        reference = json.loads(raw)
    result_file = a.results / "pilot.json" if a.results.is_dir() else a.results
    checked = verify(a.upstream, json.loads(result_file.read_bytes()), reference)
    a.output.write_text(json.dumps(checked, indent=2, allow_nan=False) + "\n")
