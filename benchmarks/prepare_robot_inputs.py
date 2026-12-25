"""Prepare only the pinned local UR5e assets required by linear joint studies."""

import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def prepare_robot_inputs(root=ROOT, output=None):
    """Reuse the checked-out Menagerie model; do not fetch the unrelated magnetic map."""
    import mujoco

    from oeal.backends.robot import prepare_ur5e
    from oeal.studies import resolve_assets

    root = Path(root)
    output = Path(output) if output is not None else root / "outputs/open-models"
    sources = json.loads((root / "examples/p6-open-models.json").read_text())["sources"]
    vendor = root / "vendor/menagerie"
    actual = subprocess.check_output(
        ["git", "-C", str(vendor), "rev-parse", "HEAD"], text=True
    ).strip()
    if actual != sources["menagerie_commit"]:
        raise ValueError("pinned Menagerie commit mismatch")
    if mujoco.__version__ != sources["mujoco_version"]:
        raise ValueError("pinned MuJoCo version mismatch")
    robot = prepare_ur5e(vendor / "universal_robots_ur5e", output)
    # Check every required file against the runtime's frozen asset lock.
    resolve_assets("ur5e_joint_v1", output)
    for name in ("motulator", "mujoco", "ur5e"):
        source = root / f"research/licenses/{name}-refinement.txt"
        shutil.copyfile(source, output / (name + "-LICENSE.txt"))
    return robot
