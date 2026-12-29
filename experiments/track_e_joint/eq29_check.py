"""Check continuous Wang Eq. 29 at two quadratures. No plant or time integration."""
import argparse
import hashlib
import json
import math
import re
import subprocess
from fractions import Fraction as F
from pathlib import Path

from benchmarks.track_e import wang

PAPER = "10.3390/app15105476"
BASE = "f84cd00b226294a5c8d50afad767a129e7cb7adf"
LEAN = Path(__file__).with_name("WangEq29.lean")
NU = 10  # rad/s synthetic harmonic. D = 1 rad/s², cutoff = NU.


def require(ok, label):
    if not ok:
        raise ValueError(label)


def sample(w):
    """Pairs give sine and cosine coefficients, in that order."""
    r = F(NU, w)
    require(w > 3*NU, "observer bandwidth")
    a, b = 1-3*r**2, 3*r-r**3
    den = a*a+b*b
    z3 = (a/den, -b/den)

    def derivative(z):
        return -NU*z[1], NU*z[0]

    # Reconstruct the other states from rows three and one, then
    # substitute all three harmonics directly into the three ODEs.
    z1 = tuple(-v/w**3 for v in derivative(z3))
    z2 = tuple(d+3*w*v for d, v in zip(derivative(z1), z1, strict=True))
    columns = (z1, z2, z3)
    for i, d in enumerate((1, 0)):
        zd = tuple(derivative(z)[i] for z in columns)
        u = -d
        rhs = (z2[i]-3*w*z1[i], z3[i]-3*w**2*z1[i]+u, -w**3*z1[i])
        require(rhs == zd, "Eq. 29 harmonic rates")
        # Eq. 28 at zero states with the same prescribed input. Choosing
        # PI=-2d merely makes the shared pointwise routine return that input.
        rates, drive = wang._terms((0, 0, 0), (0, 0, 0), -2*d, 0, 0, d)
        require(drive == u and rates == (0, 0, 0), "literal Eq. 28 balance")
        if d:
            require(rhs[1]+d != zd[1], "erroneously inserted f_n")
            require(u != rates[1], "Eq. 29 and Eq. 28 zero states must differ")
    err2 = (z3[0]-1)**2+z3[1]**2
    require(err2 == r**2*(9+3*r**2+r**4)/(1+r**2)**3, "squared error")
    require(err2 >= (2*r)**2, "lower bound")
    return dict(w_per_s=w, beta=[3*w, 3*w**2, w**3], r=str(r),
                coefficients_sin_cos=[[str(v) for v in pair] for pair in columns],
                squared_relative_error=str(err2), relative_limsup=math.sqrt(err2),
                lower_bound=str(2*r), eq28_relative_limsup=1)


def proof():
    version = subprocess.check_output(["lean", "--version"], text=True).strip()
    require(version.startswith("Lean (version 4.29.0,"), "Lean 4.29.0 required")
    stdout = subprocess.check_output(["lean", LEAN.name], cwd=LEAN.parent, text=True,
                                     stderr=subprocess.STDOUT)
    axioms = {}
    for line in stdout.splitlines():
        m = re.fullmatch(r"'WangEq29\.(\w+)' depends on axioms: \[([^\]]*)\]", line)
        require(m and m[1] not in axioms, "Lean report")
        deps = m[2].split(", ")
        require(set(deps) <= {"propext", "Classical.choice", "Quot.sound"}, "axiom")
        axioms[m[1]] = deps
    require(set(axioms) == {"transfer", "errorNorm", "cubic", "lower", "beyond"},
            "theorem list")
    return dict(version=version, axioms=axioms, scope="selected algebra only")


def report():
    require(wang.DOI == PAPER, "wrong OEAL binding")
    return dict(doi=PAPER, base=BASE, article=wang.URL, lean=proof(),
                source_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in (LEAN, Path(__file__), Path(wang.__file__))},
                input=dict(nu_rad_s=NU, D_rad_s2=1, theta_rad=0, f_rad_s2=0,
                           normalized_drive="b0*u = -D sin(nu*t)", cutoff_per_s=NU),
                scope="Continuous observer with prescribed input. No closed-loop or robot claim.",
                samples=[sample(w) for w in (60, 120, 240, 480, 960)],
                scientific_acceptance="not_evaluated")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    raw = (json.dumps(report(), indent=2, sort_keys=True)+"\n").encode()
    if args.verify:
        require(args.output.read_bytes() == raw, "receipt mismatch")
    else:
        with args.output.open("xb") as dst:
            dst.write(raw)
    print(hashlib.sha256(raw).hexdigest(), "5 theorems and 5 harmonic checks")
