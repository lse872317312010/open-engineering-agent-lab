"""Verify a fully extracted, unmodified bundle. Python standard library only."""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REV = "1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f"
DOIS = {"10.3390/machines13070573", "10.3390/en17122974",
        "10.3390/app15105476", "10.3390/en18081914"}


def need(ok, label):
    if not ok:
        raise ValueError(str(label))


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read_manifest(path, folder):
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        checksum, filename = line.split("  ", 1)
        file = folder/filename
        need(re.fullmatch(r"[0-9a-f]{64}", checksum) and not Path(filename).is_absolute()
             and ".." not in Path(filename).parts and filename not in values
             and file.is_file() and not file.is_symlink() and digest(file) == checksum, filename)
        values[filename] = checksum
    return values


def verify(root=ROOT):
    manifest = root/"SHA256SUMS"
    files = read_manifest(manifest, root)
    tree = set()
    for p in root.rglob("*"):
        need(not p.is_symlink(), "archive must not contain a link")
        if not p.is_file() or p == manifest or "__pycache__" in p.parts:
            continue
        tree.add(p.relative_to(root).as_posix())
    need(tree == set(files), "missing or unexpected members")
    for ledger in root.rglob("ledger/*.json"):
        need(hashlib.sha256(ledger.read_bytes().rstrip(b"\n")).hexdigest() == ledger.stem,
             "canonical ledger digest "+ledger.name)
    primary = (root/"reports/results.json").is_file()
    index = root/("reports/results.json" if primary else "results.json")
    result = json.loads(index.read_bytes())
    need(result["main"] == REV and set(result["papers"]) == DOIS, "pin or DOI collection")
    if primary:
        tests = json.loads((root/"checks/ui.json").read_bytes())["tests"]
        need(len(tests) == 8, "UI coverage")
    for doi, data in result["papers"].items():
        need(data["doi"] == doi and data["scientific_acceptance"] == "not_evaluated", doi)
        if primary:
            need(data["execution"] == "synthetic_sampled_closed_loop"
                 and not data["author_reproduction"] and not data["hardware_experiment"], doi)
            for path, check in (("report", "report_sha256"), ("frozen_inputs", "inputs_sha256"),
                                ("inputs_and_evidence", "result_sha256")):
                need(files[data[path]] == data[check], data[path])
            for width in (1366, 390):
                test, = [t for t in tests if t["paper"] == data["name"] and t["width"] == width]
                need(not test["errors"] and test["sha256"] == data["report_sha256"]
                     and sorted(t["name"] for t in test["runs"]) == sorted(data["runs"]),
                     "UI regression "+doi)
            rows = {".npz": 0, ".csv": 0}
            paths = {}
            for name, run in data["runs"].items():
                need(run["comparator"] in data["runs"] and run["comparator"] != name
                     and run["comparison"]["reference"] == run["comparator"], name)
                ledger = run["ledger"]
                need(ledger in files and Path(ledger).stem == run["ledger_object_sha256"], name)
                for item in run["raw"]:
                    need(files[item["path"]] == item["sha256"], item["path"])
                    p = Path(item["path"])
                    need(p.name not in paths, "duplicate raw member "+p.name)
                    paths[p.name] = item["sha256"]
                    rows[p.suffix] += item["rows"]
                    if p.suffix == ".csv":
                        with (root/p).open("rb") as f:
                            need(sum(1 for _ in f)-1 == item["rows"], p)
            need(rows[".csv"] == data["csv_rows"]
                 and rows[".npz"] == data["additional_inner_rows"], "row count "+doi)
            repeat = json.loads((root/"checks"/(data["name"]+"-repeat.json")).read_bytes())
            need(paths == repeat["file_sha256"], data["name"]+" repeat inventory")
        else:
            need(files[data["summary"]] == data["summary_sha256"], doi)
            for filename, checksum in data["attachments"].items():
                need(files[filename] == checksum, filename)
    if primary:
        need((result["case_count"], result["csv_rows"], result["additional_inner_rows"])
             == (45, 348354, 900015), "row or case count")
    print(json.dumps(dict(main=REV, checked_files=len(files), dois=len(DOIS),
                          index_sha256=digest(index), manifest_sha256=digest(manifest))))
    return primary


def checkout():
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    need(revision == REV, "use the documented detached pin")
    subprocess.run(["git", "diff", "--exit-code", "--quiet", "HEAD", "--", "src/oeal"],
                   check=True)
    read_manifest(ROOT/"logs/original.sha256", Path.cwd())
    source = ROOT/"logs/patch-files.sha256"
    if source.exists():
        need(read_manifest(source, Path.cwd()) == read_manifest(source, ROOT/"source"),
             "patch and delivered sources differ")
    print("Checked exact checkout and source bytes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", action="store_true", help="also check the current OEAL tree")
    args = parser.parse_args()
    verify()
    if args.checkout:
        checkout()
