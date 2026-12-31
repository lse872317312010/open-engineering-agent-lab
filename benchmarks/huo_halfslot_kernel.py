"""Huo prior source-clock conditional half-slot transport; no controller sweep."""
import argparse
import cmath
import hashlib
import json
import math
import os
import secrets
import stat
from pathlib import Path

from benchmarks import jakobeit_stratified as atom

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.15938/j.emc.2024.09.014"
PINS = {
    "benchmarks/huo_source_dac.py":
        "99326e6dc0b0cf6e4770c87214e39bcf552109b7c3f1d715482e35b8f63e9eb1",
    "benchmarks/huo_source_sim_bode.py":
        "a5a1f9754768821343107676c7f2b49bfb4027e9746229a7b3b03316d4d3d352",
    "examples/paper/huo_paper_binding.md":
        "d7961d4397baabbedb6e6b0505226e378a3d4b0242c1fc64cb3afd94fb42360b",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
}
HISTORICAL_PDF_SHA = "840e691c5528b51bad8f3c7c7fba9cc621bf63cf60fad1a6a0a417584c0234a9"
T = 50e-6
H = T/2
FREQS = (653,821,1370,712,1250)
IMAGES = (-2,-1,0,1,2)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def checked_source():
    for name,h in PINS.items():
        p = ROOT/name
        if p.resolve() != p or sha(p.read_bytes()) != h:
            raise ValueError("prior reviewed source transcription differs")


def require_domain(f,n,d):
    if not math.isfinite(f) or not 0<f<1/(2*T) or n not in IMAGES or d not in (0,H):
        raise ValueError("reviewed baseband and illustrative timing hypotheses only")


def sinc(x):
    return math.sin(x)/x if x else 1.


def kernel(f,n,d,a,b):
    require_domain(f,n,d)
    w = math.tau*(f+n/T)
    if not all(math.isfinite(x) for v in (a,b) for x in (v.real,v.imag)):
        raise ValueError("finite slot coefficients required")
    return sinc(w*H/2)*cmath.exp(-1j*w*(d+H/2))*(a+b*cmath.exp(-1j*w*H))/2


def reference(f,n,d,a,b):
    # Independent actual interval integral, no sine-cardinal factorization.
    require_domain(f,n,d)
    s = -1j*math.tau*(f+n/T)
    def integral(t0,t1):
        return (cmath.exp(s*t1)-cmath.exp(s*t0))/s
    return (a*integral(d,d+H)+b*integral(d+H,d+T))/T


def phase(v):
    return math.degrees(cmath.phase(v))


def row(f,d):
    w = math.tau*f
    # Nonnegative real weights with unit DC average; signed and complex
    # cases explicitly outside that class, not models of author control.
    weights = {
        "first_slot_only": (2,0),
        "equal_same_sample": (1,1),
        "second_slot_only": (0,2),
        "ideal_second_slot_advance": (1,cmath.exp(1j*w*H)),
        "signed_counterexample": (3,-1),
    }
    result = {}
    for name,(a,b) in weights.items():
        out = [kernel(f,n,d,a,b) for n in IMAGES]
        oracle = [reference(f,n,d,a,b) for n in IMAGES]
        err = max(abs(x-y) for x,y in zip(out,oracle,strict=True))
        if err>1e-12:
            raise ValueError("interval-integral parity differs")
        result[name] = dict(fundamental_real=out[2].real, fundamental_imag=out[2].imag,
                            fundamental_phase_deg=phase(out[2]),
                            fundamental_magnitude=abs(out[2]),
                            image_magnitudes=[abs(v) for v in out],
                            interval_integral_parity=err)
    lo, hi = -360*f*(d+1.5*H), -360*f*(d+.5*H)
    # For normalized nonnegative real weights, angle is within the two
    # halfslot phasors (<pi apart); magnitude min at equal weights.
    maglo, maghi = sinc(w*T/2),sinc(w*H/2)
    for a in (0.,.25,.5,1.,1.5,1.75,2.):
        v=kernel(f,0,d,a,2-a)
        if not lo-1e-12<=phase(v)<=hi+1e-12 or not maglo-1e-12<=abs(v)<=maghi+1e-12:
            raise ValueError("nonnegative-weight envelope differs")
    v=kernel(f,0,d,1,1)
    ordinary=sinc(w*T/2)*cmath.exp(-1j*w*(d+T/2))
    ideal=sinc(w*H/2)*cmath.exp(-1j*w*(d+H/2))
    if (abs(v-ordinary)>1e-12 or abs(kernel(f,0,d,1,weights["ideal_second_slot_advance"][1])
                                    -ideal)>1e-12
            or any(result["ideal_second_slot_advance"]["image_magnitudes"][i]>1e-12
                   for i in (1,3))
            or lo<=result["signed_counterexample"]["fundamental_phase_deg"]<=hi):
        raise ValueError("hold or counterexample identity differs")
    return dict(frequency_Hz=f, illustrative_issue_delay_us=d*1e6,
                nonnegative_normalized_phase_interval_deg=[lo,hi],
                nonnegative_normalized_magnitude_interval=[maglo,maghi],
                ordinary_hold_phase_deg=phase(ordinary),
                ideal_advance_phase_deg=phase(ideal),
                conditional_phase_improvement_deg=phase(ideal)-phase(ordinary),
                cases=result)


def replay():
    checked_source()
    return dict(doi=DOI, prior_historical_pdf_sha256=HISTORICAL_PDF_SHA,
                current_source_pdf_bytes_verified=False, runtime_pins=PINS,
                runner_sha256=sha(Path(__file__).read_bytes()), source_control_period_us=50,
                source_single_sample_double_update=True, conditional_halfslot_us=25,
                actual_issue_epoch_verified=False, actual_slot_weights_verified=False,
                actual_closed_loop_phase_inferred=False, native_replayed=False,
                original_numerical_acceptance=False, independent_hardware=False,
                image_indices=IMAGES, rows=[row(f,d) for f in FREQS for d in (0,H)])


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--verify-only",action="store_true")
    a=p.parse_args(argv)
    path=atom.checked_output(a.output,ROOT,a.verify_only)
    with atom.output_directory(path) as fd:
        raw=(json.dumps(replay(),sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        atom.checked_output(path,ROOT,a.verify_only)
        atom.same_parent(path,fd)
        if a.verify_only:
            f=os.open(path.name,os.O_NOFOLLOW|os.O_NONBLOCK|os.O_RDONLY,dir_fd=fd)
            with os.fdopen(f,"rb") as stream:
                info=os.fstat(stream.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_size!=len(raw)
                        or stream.read(len(raw)+1)!=raw):
                    raise ValueError("exact existing result differs")
            return
        name=".huo-kernel-stage-"+secrets.token_hex(16)
        stage=os.open(name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600,dir_fd=fd)
        try:
            atom.write_stage(stage,raw)
            atom.checked_output(path,ROOT,False)
            atom.same_parent(path,fd)
            os.link(name,path.name,src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
        finally:
            os.unlink(name,dir_fd=fd)


if __name__=="__main__":
    main()
