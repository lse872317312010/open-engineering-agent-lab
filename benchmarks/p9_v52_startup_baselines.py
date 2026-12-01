"""Compare six complete startup TSV files with their frozen v52 counterparts."""

import argparse
import hashlib
import json
from pathlib import Path

MANIFEST = Path(__file__).with_name("assets") / "p9-v52-startup-baselines.json"
MANIFEST_SHA256 = "a6a5db8ff34b2ec954a5f52da58725d67ddc558beac3096b03497b3b246f0a20"
CASES = ("nominal", "holdout", "mirror")
ARMS = {"native_foc": "native_foc", "target_gain": "observer_vhz_target_gain"}


def verify_baselines(traces_dir, archived_manifest_path, resolution):
    """Return full-file SHA-256 by v53 relative path for one plant-step resolution."""
    if type(resolution) is int:
        resolution = {1: "coarse", 2: "refined"}.get(resolution)
    if resolution not in ("coarse", "refined"):
        raise ValueError("use coarse (1 integration substep) or refined (2 integration substeps)")
    manifest_bytes = Path(archived_manifest_path).read_bytes()
    if hashlib.sha256(manifest_bytes).hexdigest() != MANIFEST_SHA256:
        raise ValueError("v52 startup baseline manifest fingerprint mismatch")
    expected = json.loads(manifest_bytes)["resolutions"][resolution]["traces"]
    observed = {}
    for case in CASES:
        for current_arm, archived_arm in ARMS.items():
            rel = f"{case}/{current_arm}.tsv"
            fingerprint = hashlib.sha256((Path(traces_dir) / rel).read_bytes()).hexdigest()
            if fingerprint != expected[f"{case}/{archived_arm}.tsv"]:
                raise ValueError(f"{resolution} {rel} differs from the v52 baseline")
            observed[rel] = fingerprint
    return observed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("traces_dir", type=Path)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--resolution", required=True, choices=("coarse", "refined"))
    args = parser.parse_args()
    print(json.dumps(verify_baselines(args.traces_dir, args.manifest, args.resolution), indent=2))
