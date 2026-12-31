"""Replay the public motor, audit archived field evidence or run a fresh native solve."""

import argparse
import subprocess
import sys
from pathlib import Path


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("command", choices=("run", "check-published", "field"))
    cli.add_argument("--output", type=Path, default=Path("repeat"))
    cli.add_argument("--results", type=Path, default=Path("expected"))
    cli.add_argument("--solver", type=Path)
    args = cli.parse_args()
    root = Path(__file__).resolve().parent
    scripts = root / "benchmarks/hu_field"
    table = root / "plant.json.gz"
    sources = root / "p9-source"

    def invoke(script, *flags):
        subprocess.run([sys.executable, str(scripts / script), *flags], check=True)

    if args.command == "run":
        invoke(
            "simulate.py",
            "--hu-source",
            root / "hu-source",
            "--p9",
            sources,
            "--table",
            table,
            "--output",
            args.output,
        )
        invoke(
            "audit_field.py", args.output, "--table", table, "--report", args.output / "report.json"
        )
    elif args.command == "field":
        if args.solver is None:
            cli.error("field requires --solver /path/to/femmcli")
        invoke(
            "field_witness.py",
            "--results",
            args.results,
            "--table",
            table,
            "--p9",
            sources,
            "--solver",
            args.solver.resolve(),
            "--folder",
            args.output,
        )
    else:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            invoke(
                "audit_field.py",
                root / "expected",
                "--table",
                table,
                "--report",
                Path(tmp) / "report.json",
            )
        invoke(
            "field_witness.py",
            "--results",
            root / "expected",
            "--table",
            table,
            "--p9",
            sources,
            "--folder",
            root / "native",
        )
        invoke("test_field.py", root / "expected", "--table", table)


if __name__ == "__main__":
    main()
