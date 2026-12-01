import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import p9_v52_startup_baselines as baselines  # noqa: E402


def test_release_manifest_pins_both_reports_and_all_twelve_traces():
    raw = baselines.MANIFEST.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == baselines.MANIFEST_SHA256
    manifest = json.loads(raw)
    assert manifest["source"]["site_version"] == "v52"
    assert manifest["source"]["commit"] == "2bf696be87f4c526ce607a9e6d82eefefeef6bdc"
    archived_paths = {
        f"{case}/{arm}.tsv"
        for case in ("nominal", "holdout", "mirror")
        for arm in ("native_foc", "observer_vhz_target_gain")
    }
    for substeps, name in enumerate(("coarse", "refined"), start=1):
        archived = manifest["resolutions"][name]
        assert archived["integration_substeps"] == substeps
        assert archived["traces"].keys() == archived_paths
        assert len(bytes.fromhex(archived["report_sha256"])) == 32


@pytest.mark.parametrize(("resolution", "name"), [(1, "coarse"), ("refined", "refined")])
def test_all_files_and_alias_must_match_exact_bytes(tmp_path, monkeypatch, resolution, name):
    expected, current = {}, {}
    for case in ("nominal", "holdout", "mirror"):
        (tmp_path / case).mkdir()
        for new, old in [("native_foc", "native_foc"), ("target_gain", "observer_vhz_target_gain")]:
            path = f"{case}/{new}.tsv"
            content = f"{case}\t{old}\r\n".encode()
            (tmp_path / path).write_bytes(content)
            current[path] = hashlib.sha256(content).hexdigest()
            expected[f"{case}/{old}.tsv"] = current[path]
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"resolutions": {name: {"traces": expected}}}))
    monkeypatch.setattr(
        baselines, "MANIFEST_SHA256", hashlib.sha256(manifest.read_bytes()).hexdigest()
    )
    assert baselines.verify_baselines(tmp_path, manifest, resolution) == current
    changed = tmp_path / "mirror" / "target_gain.tsv"
    changed.write_bytes(changed.read_bytes().replace(b"\r\n", b"\n"))
    with pytest.raises(ValueError, match="mirror/target_gain.tsv"):
        baselines.verify_baselines(tmp_path, manifest, resolution)


def test_refuses_rewritten_archive_manifest(tmp_path):
    manifest = tmp_path / "edited.json"
    manifest.write_bytes(baselines.MANIFEST.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="manifest fingerprint mismatch"):
        baselines.verify_baselines(tmp_path, manifest, 1)
