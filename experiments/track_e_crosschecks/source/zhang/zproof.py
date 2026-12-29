"""Check Lean 4.29.0 output, axiom allowlist and altered conclusions."""
import hashlib
import re
import subprocess
import tempfile
from pathlib import Path

from bounds import require

SOURCE = Path(__file__).with_name("ZhangSampling.lean")
NEGATIVES = {
    "cascade": ("1-s*eM = (1+q^2*s^2)", "1-s*eM = (1-q^2*s^2)"),
    "coordinates": ("jm*jl*(am-al) = jl*hold-k*(jm+jl)*twist",
                    "jm*jl*(am-al) = jl*hold+k*(jm+jl)*twist"),
    "telescope": ("z+h*ki*(r-w)", "z+h*ki*(r+w)"),
    "productRadius": ("≤ m.natAbs*s+r*(n.natAbs+s)", "≤ m.natAbs*s+r*n.natAbs"),
    "taylorUnits": ("^13*2^60 <", "^13*2^60 >"),
    "scaleConflict": ("2*46*c ≤ 127", "2*45*c ≤ 127"),
}


def run(path):
    return subprocess.run(["lean", path.name], cwd=path.parent, text=True, timeout=120,
                          check=False, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def checked():
    version = subprocess.check_output(["lean", "--version"], text=True).strip()
    require(version.startswith("Lean (version 4.29.0,"), "use Lean 4.29.0")
    result = run(SOURCE)
    result.check_returncode()
    ax = {}
    for line in result.stdout.splitlines():
        m = re.fullmatch(r"'ZhangSampling\.(\w+)' (?:does not depend on any axioms|"
                         r"depends on axioms: \[([^\]]*)\])", line)
        require(m and m[1] not in ax, "invalid theorem report")
        deps = m[2].split(", ") if m[2] else []
        require(not set(deps)-{"propext", "Classical.choice", "Quot.sound"}, "invalid axiom")
        ax[m[1]] = deps
    require(set(ax) == set(NEGATIVES), "theorem coverage changed")
    code = SOURCE.read_text(encoding="utf-8")
    failures = {}
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)/"Counterexample.lean"
        for theorem, (good, bad) in NEGATIVES.items():
            require(code.count(good) == 1, "ambiguous mutation")
            path.write_text(code.replace(good, bad), encoding="utf-8")
            out = run(path)
            match = re.search(r"^Counterexample.lean:(\d+):\d+: error: .+", out.stdout, re.M)
            start = code[:code.index("theorem "+theorem+" ")].count("\n")+1
            end = code[:code.find("\n\n", code.index("theorem "+theorem+" "))].count("\n")+1
            require(out.returncode != 0 and match and start <= int(match[1]) <= end
                    and "sorryAx" in out.stdout, "missing negative rejection "+theorem)
            failures[theorem] = dict(original=good, replacement=bad, exit_code=out.returncode,
                                     first_error=match[0])
    return dict(version=version, status="checked", axioms=ax, stdout=result.stdout,
                source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                rejected=failures, scope="selected algebra only, no numerical proof")


if __name__ == "__main__":
    import json
    print(json.dumps(checked(), ensure_ascii=False, indent=2))
