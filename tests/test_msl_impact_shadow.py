"""Offline regression cases; no workflow invocation."""

import hashlib
import subprocess

from tools.msl_impact_shadow import GAZ, classify, current_path, inspect, load_review


def change(path, status="A", old="000000", new="100644"):
    return {"path": path, "status": status, "old_mode": old, "new_mode": new}


def decision(paths, **overrides):
    review, _ = load_review()
    args = {"branch": "main", "event": "push", "identity_ok": True, "exact_review_ok": True}
    args.update(overrides)
    return classify(paths, manifest=review, **args)


def test_path_model_and_hypothetical_exact_gaz():
    d = decision([change(GAZ)])
    assert d["current_workflow_model_trigger"] and d["current_tidy_model_trigger"]
    assert d["proposed_shadow"] == "REVIEWED_GAZ_ONLY"
    assert d["skip_authorized"] is False
    assert d["general_dependency_rich_test_parity"] == "NOT_ESTABLISHED"
    assert not current_path("benchmarks/nested/identification.py")
    assert current_path("benchmarks/frontier_other_identification.py")
    assert decision([change(GAZ)], branch="codex/msl-identification")[
        "current_tidy_model_trigger"
    ] is False


def test_resource_and_mixed_changes():
    for path in [
        "benchmarks/fit_msl_identification.py", "src/oeal/thermal_identification.py",
        ".github/workflows/msl-identification.yml", "models/modelica/OEALMSLParametric.mo",
        "models/modelica/export-msl-parametric.mos", "docs/msl-identification-contract.md",
        "benchmarks/p6-requirements.txt", "benchmarks/build_msl_parametric.py",
        "benchmarks/msl_parametric_drive_adapter.py",
    ]:
        alone = decision([change(path)])
        assert alone["proposed_shadow"] == "FULL"
        assert alone["expanded_physical_matches"] == [path]
        mixed = decision([change(GAZ), change(path)])
        assert mixed["current_workflow_model_trigger"]
        assert mixed["proposed_shadow"] == "FULL"


def test_unknown_and_nonregular_fail_closed():
    for paths in [
        [], [change("docs/new.md")], [change(GAZ), change("docs/new.md")],
        [change(GAZ), change(GAZ)], [change(GAZ, "D", "100644", "000000")],
        [change(GAZ, "A", "000000", "120000")],
        [change(GAZ, "M", "100755", "100644")],
    ]:
        assert decision(paths)["proposed_shadow"] == "FULL"
    for overrides in [
        {"event": "workflow_dispatch"}, {"branch": "feature"},
        {"identity_ok": False}, {"exact_review_ok": False},
    ]:
        assert decision([change(GAZ)], **overrides)["proposed_shadow"] == "FULL"


def test_exact_git_inputs_and_dynamic_change(tmp_path, monkeypatch):
    """Build a miniature Git fixture; the synthetic manifest is not review evidence."""
    repo = tmp_path / "repo"
    repo.mkdir()

    def run(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args]).decode().strip()

    run("init", "-q")
    run("config", "user.email", "fixture@example.invalid")
    run("config", "user.name", "Fixture")
    physical = "benchmarks/fit_msl_identification.py"
    source = b"pass\n"
    candidate = b"import json\n"

    def put(path, data):
        p = repo / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)

    def commit(message):
        run("add", ".")
        run("commit", "-qm", message)
        return run("rev-parse", "HEAD")

    put(physical, source)
    base = commit("base")
    put(GAZ, candidate)
    head = commit("gaz")
    def sha(b):
        return hashlib.sha256(b).hexdigest()

    review = {
        "review_base": base, "closure": {physical: sha(source)}, "resources": {},
        "reviewed_gaz": {GAZ: sha(candidate)},
    }
    monkeypatch.setattr("tools.msl_impact_shadow.load_review", lambda: (review, "fixture-only"))
    result = inspect(repo, base, head, "main", "push")
    assert result["proposed_shadow"] == "REVIEWED_GAZ_ONLY"
    assert result["pin_mismatches"] == []
    assert inspect(repo, base, run("rev-parse", "HEAD^{tree}"), "main", "push")[
        "proposed_shadow"
    ] == "FULL"
    put(GAZ, b"import importlib\nimportlib.import_module('oeal.thermal_identification')\n")
    dynamic_head = commit("dynamic")
    result = inspect(repo, head, dynamic_head, "main", "push")
    assert result["proposed_shadow"] == "FULL"
    assert result["pin_mismatches"] == [GAZ]
    put(GAZ, candidate)
    put(physical, b"changed\n")
    mixed = commit("mixed")
    result = inspect(repo, base, mixed, "main", "push")
    assert result["proposed_shadow"] == "FULL"
    assert physical in result["pin_mismatches"]
    assert inspect(repo, mixed, base, "main", "push")["proposed_shadow"] == "FULL"
