import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
import p9_run_paper as runner  # noqa: E402

CASES = json.loads(runner.CATALOG.read_bytes())["cases"]
REF, SECOND = CASES


@pytest.mark.parametrize(
    "value, kind",
    [
        (REF["doi"].lower(), "doi"),
        ("https://doi.org/" + REF["doi"], "doi_url"),
        (REF["urls"][0], "source_url"),
        (REF["urls"][1], "source_url"),
        (SECOND["doi"], "doi"),
        (SECOND["urls"][0], "source_url"),
    ],
)
def test_registered_identifiers(value, kind):
    assert runner.identify(value, CASES)[1]["kind"] == kind


def test_local_pdf_edition_and_unknown_paper(tmp_path):
    pdf = tmp_path / "input.pdf"
    pdf.write_bytes(b"test edition")
    reference = {**REF, "pdf_sha256": runner.digest(pdf)}
    assert runner.identify(str(pdf), [reference])[1]["sha256"] == reference["pdf_sha256"]
    for value in [str(pdf), "https://unrelated.example/" + REF["doi"], "10.1000/unregistered"]:
        with pytest.raises(ValueError, match="Unregistered"):
            runner.identify(value, CASES)


def test_preserves_existing_evidence(tmp_path):
    existing = tmp_path / "evidence"
    existing.mkdir()
    sentinel = existing / "keep"
    sentinel.write_text("old")
    with pytest.raises(SystemExit) as exc:
        runner.main([REF["doi"], "--output", str(existing)])
    assert exc.value.code == 2
    assert sentinel.read_text() == "old"


def test_control_transfer_requires_the_matching_controller_paper(tmp_path, capsys):
    target = tmp_path / "target"
    with pytest.raises(SystemExit):
        runner.main([REF["doi"], "--target-spmsm", "--output", str(target)])
    assert "ECCE 2022 DOI" in capsys.readouterr().err
    assert not target.exists()


def test_target_table_override_is_specific_to_transfer_mode(tmp_path, capsys):
    target = tmp_path / "target"
    with pytest.raises(SystemExit):
        runner.main([SECOND["doi"], "--table", "field.json", "--output", str(target)])
    assert "--table applies to --target-spmsm" in capsys.readouterr().err
    assert not target.exists()


def test_startup_mode_belongs_to_pmsm_and_excludes_other_transfer(tmp_path, capsys):
    for flags, paper, message in (
        (["--target-startup"], REF, "ECCE 2022 DOI"),
        (["--target-multiphysics"], REF, "ECCE 2022 DOI"),
        (["--target-multiphysics", "--target-startup"], SECOND, "not allowed"),
        (
            ["--target-multiphysics", "--table", str(tmp_path / "absent")],
            SECOND,
            "paper-drive-coupling.zip",
        ),
        (["--target-startup", "--target-spmsm"], SECOND, "not allowed"),
        (
            ["--target-startup", "--table", str(tmp_path / "missing")],
            SECOND,
            "paper-startup-control.zip",
        ),
    ):
        output = tmp_path / "new"
        with pytest.raises(SystemExit):
            runner.main([paper["doi"], "--output", str(output), *flags])
        assert message in capsys.readouterr().err
        assert not output.exists()


@pytest.mark.parametrize(
    "fail_at", [None, "p9_startup_switching.py", "missing_output", "changed_input"]
)
def test_startup_launcher_dispatches_auditable_outputs_atomically(tmp_path, monkeypatch, fail_at):
    from types import SimpleNamespace

    root = tmp_path / "kit"
    benchmarks = root / "benchmarks"
    catalog_text = runner.CATALOG.read_bytes()
    monkeypatch.setattr(runner, "ROOT", benchmarks)
    monkeypatch.setattr(runner, "CATALOG", benchmarks / "p9-paper-catalog.json")
    upstream = root / "upstream"
    (upstream / "motulator").mkdir(parents=True)
    table = root / "inputs/cycle-plant.json"
    table.parent.mkdir()
    table.write_text("table bytes")
    dest = tmp_path / "evidence"
    _, inputs = runner.startup_experiment(upstream, table, dest)
    for p in inputs:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(p.name)
    runner.CATALOG.write_bytes(catalog_text)
    (root / "SHA256SUMS").write_text("kit manifest")
    calls = []
    cfg = {"upstream_commit": "test-commit", "source_tree_sha256": "test-digest"}

    def execute(argv, env, check):
        name = Path(argv[1]).name
        calls.append(name)
        assert str(root / "src") == env["PYTHONPATH"].split(runner.os.pathsep)[0]
        assert not check
        if name == fail_at:
            return SimpleNamespace(returncode=41)
        if name == "p9_startup_authority.py":
            if fail_at == "missing_output":
                return SimpleNamespace(returncode=0)
            if fail_at == "changed_input":
                table.write_text("changed during run")
        path = Path(argv[argv.index("--output") + 1])
        if name == "p9_target_startup.py":
            path = path / "report.json"
            payload = {"cases": [{"controllers": {"target_gain": {"controller_config": cfg}}}]}
        elif name == "p9_startup_switching.py":
            path = path / "switching.json"
            payload = {"case": "switching"}
        else:
            payload = {"stage": name}
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(runner.subprocess, "run", execute)
    args = [SECOND["doi"], "--target-startup", "--output", str(dest)]
    if fail_at in ("missing_output", "changed_input"):
        with pytest.raises(RuntimeError, match="Missing startup-stage|changed during"):
            runner.main(args)
        assert not dest.exists()
        return
    rc = runner.main(args)
    if fail_at:
        assert rc == 41 and not dest.exists() and not list(tmp_path.glob(".p9-*"))
        return
    assert rc == 0
    assert calls == [
        "p9_target_startup.py",
        "p9_target_startup.py",
        "p9_startup_verify.py",
        "p9_startup_switching.py",
        "p9_startup_authority.py",
    ]
    record = json.loads((dest / "run.json").read_bytes())
    assert record["experiment"] == "spmsm_target_startup" and record["paper"]["kind"] == "doi"
    assert record["upstream_commit"] == cfg["upstream_commit"]
    assert record["upstream_python_tree_sha256"] == cfg["source_tree_sha256"]
    assert record["kit_manifest_sha256"] == runner.digest(root / "SHA256SUMS")
    sources = {p.relative_to(root).as_posix(): runner.digest(p) for p in inputs}
    assert record["inputs_sha256"] == {**sources, "inputs/cycle-plant.json": runner.digest(table)}
    artifacts = {
        "primary/report.json",
        "refined/report.json",
        "verification.json",
        "switching/switching.json",
        "authority.json",
    }
    assert record["artifacts_sha256"] == {k: runner.digest(dest / k) for k in artifacts}


def test_coupled_drive_evidence_uses_both_time_steps_and_pinned_reference(tmp_path, monkeypatch):
    from types import SimpleNamespace

    root = tmp_path / "kit"
    real_catalog = runner.CATALOG.read_bytes()
    monkeypatch.setattr(runner, "ROOT", root / "benchmarks")
    monkeypatch.setattr(runner, "CATALOG", runner.ROOT / "p9-paper-catalog.json")
    upstream = root / "upstream"
    (upstream / "motulator").mkdir(parents=True)
    table = root / "inputs/cycle-plant.json"
    table.parent.mkdir()
    table.write_text("field")
    out = tmp_path / "evidence"
    commands, sources = runner.multiphysics_experiment(upstream, table, out)
    for src in sources:
        src.parent.mkdir(parents=True, exist_ok=True)
        src.write_text(src.name)
    runner.CATALOG.write_bytes(real_catalog)
    stages = []

    def execute(argv, **kwargs):
        path = Path(argv[argv.index("--output") + 1])
        stages.append((Path(argv[1]).name, "--substeps" in argv))
        if path.name in ("primary", "refined"):
            path = path / "report.json"
            payload = {"upstream_python_tree_sha256": "fixed", "upstream_commit": "paper"}
        elif path.name in ("regen-sink", "sensor-refinement"):
            path = path / "report.json"
            payload = {"stage": path.parent.name}
        else:
            assert "--primary" in argv and "--refined" in argv
            payload = {"checks": 8}
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(runner.subprocess, "run", execute)
    assert runner.main([SECOND["doi"], "--target-multiphysics", "--output", str(out)]) == 0
    assert stages == [
        ("p9_startup_multiphysics.py", False),
        ("p9_startup_multiphysics.py", True),
        ("p9_multiphysics_verify.py", False),
        ("p9_startup_multiphysics.py", False),
        ("p9_regen_sink_trial.py", False),
    ]
    manifest = json.loads((out / "run.json").read_bytes())
    assert manifest["experiment"] == "spmsm_target_multiphysics"
    assert manifest["upstream_python_tree_sha256"] == "fixed"
    assert manifest["field_table_sha256"] == runner.digest(table)
    assert "benchmarks/assets/p9-v53-switched-reference.json" in manifest["inputs_sha256"]
    assert "src/oeal/multiphysics.py" in manifest["inputs_sha256"]
    assert set(manifest["artifacts_sha256"]) == {
        "primary/report.json",
        "refined/report.json",
        "verification.json",
        "sensor-refinement/report.json",
        "regen-sink/report.json",
    }


def test_tracking_launcher_selects_common_plan_and_both_physical_steps(tmp_path):
    table, up, out = tmp_path / "field", tmp_path / "up", tmp_path / "output"
    commands, sources = runner.tracking_experiment(up, table, out)
    assert commands[0] == [
        runner.ROOT / "p9_tracking_plan.py",
        "--table",
        table,
        "--output",
        out / "plan",
    ]
    for command in commands[1:]:
        assert command[command.index("--plan") + 1] == out / "plan"
    for command in commands[1:5]:
        assert command[command.index("--upstream") + 1] == up
    assert commands[-1][-1] == out / "field-witness"
    assert [c[c.index("--substeps") + 1] for c in commands if "--substeps" in c] == ["2"]
    assert commands[1][-1] == out / "primary" and commands[2][-1] == out / "refined"
    for c in commands[3:5]:
        assert c[c.index("--refined") + 1] == out / "refined"
        assert c[c.index("--primary") + 1] == out / "primary"
    assert runner.ROOT / "assets/p9-tracking-protocol.json" in sources
    assert runner.ROOT / "p9_startup_multiphysics.py" in sources
    assert len(sources) == len(set(sources))
    with pytest.raises(SystemExit):
        runner.main([REF["doi"], "--target-tracking", "--output", str(out)])
    assert not out.exists()
