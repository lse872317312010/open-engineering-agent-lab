"""Wang indexed Eq19 vs finite-R paired within-carrier ripple, not a controller replay."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

from benchmarks import wang_pwm_split as w
from oeal.foc import average_svpwm

DOI = "10.3390/wevj14030064"
ROOT = Path(__file__).resolve().parents[1]
SOURCE = "benchmarks/wang_vfs_ripple_equation.md"
PINS = {
    "benchmarks/wang_pwm_split.py": (
        "f7a2bdab05c87c8afc13c915f9f2323b6dab4804627d2195d149aa1635c26ee7"
    ),
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    SOURCE: "ef3b641882b43eadc699d4c4f9561ac9c4079fcb61914627de592c7df080fe46",
}
CONDITIONS = ((.88,5000),(1.,5000),(1.,4000),(1.,8000))
RPM = 8000
OMEGA = RPM*w.P*math.tau/60
EPS = 1e-12


def check_duty(d):
    if min(d) <= EPS or max(d) >= 1-EPS:
        raise ValueError("fixture strict interior duty boundary")
    if min(abs(x-y) for i,x in enumerate(d) for y in d[i+1:]) <= EPS:
        raise ValueError("fixture strict distinct duty boundary")


def comparison(m, fs, angle_deg, i0=0j, rotor_offset=-math.pi/2):
    angle = math.radians(angle_deg)
    cmd = m*w.BUS/math.sqrt(3)*complex(math.cos(angle), math.sin(angle))
    va,vb,d = average_svpwm(cmd.real,cmd.imag,w.BUS)
    try:
        check_duty(d)
    except ValueError as exc:
        return {"angle_deg":angle_deg,"admitted":False,"reason":str(exc)}
    target = complex(va,vb)
    halves = [
        [(dt*5000/fs,bits) for dt,bits in w.half_wave(d,{},"conventional",up)]
        for up in (False,True)
    ]
    seq = halves[0]+halves[1]
    same_mean_error = max(abs(w.average(h)-target) for h in halves)
    rotor = angle+rotor_offset
    switched = w.trajectory(seq,RPM,rotor,i=i0)
    average = w.trajectory([(dt,d) for dt,_ in seq],RPM,rotor,i=i0)
    x = 0j
    undamped = 0j
    native_err = peak_r = peak_0 = gap = 0.
    delta_bound_violation = 0.
    t = 0.
    k = 0
    half_rows = []
    for half in halves:
        start_r = x
        reset_0 = 0j
        increments = []
        local_peak_r = local_peak_0 = 0.
        for dt,bits in half:
            force = (w.voltage(bits)-target)/w.L
            increments.append((force*dt).real)
            for _ in range(16):
                h = dt/16
                decay = math.exp(-w.R/w.L*h)
                # Independent paired ripple equation: PM forcing and base current cancel.
                x = decay*x - math.expm1(-w.R/w.L*h)*force/(w.R/w.L)
                undamped += h*force
                reset_0 += h*force
                t += h
                k += 1
                native_delta = complex(*switched[k][1:])-complex(*average[k][1:])
                native_err = max(native_err,abs(native_delta-x))
                peak_r = max(peak_r,abs(x.real))
                peak_0 = max(peak_0,abs(undamped.real))
                local_peak_r = max(local_peak_r,abs(x.real))
                local_peak_0 = max(local_peak_0,abs(reset_0.real))
                gap = max(gap,abs(x.real-undamped.real))
                # Difference obeys y'=-a*y-a*undamped, giving this norm bound.
                cap = -math.expm1(-w.R/w.L*t)*peak_0
                delta_bound_violation = max(delta_bound_violation, abs(x.real-undamped.real)-cap)
        prefix = max(abs(increments[0]),abs(sum(increments[:2])))
        half_rows.append({
            "finite_R_start_A":start_r.real,"finite_R_end_A":x.real,
            "finite_R_carried_sample_peak_A":local_peak_r,
            "Eq19_reset_peak_A":local_peak_0,"aligned_first2_prefix_peak_A":prefix,
            "prefix_vs_all_gap_A":abs(prefix-local_peak_0),
        })
    return {
        "angle_deg":angle_deg,"admitted":True,"half":half_rows,
        "native_paired_substeps_per_path":k,
        "finite_R_sample_peak_A":peak_r,"Eq19_sample_peak_A":peak_0,
        "max_native_complex_pair_error_A":native_err,
        "maximum_R_omission_A":gap,"maximum_R_omission_bound_violation_A":delta_bound_violation,
        "final_finite_R_complex_A":[x.real,x.imag],
        "final_Eq19_complex_A":[undamped.real,undamped.imag],
        "equal_mean_voltage_error_V":same_mean_error,
    }


def verify_pins():
    for name, expected in PINS.items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest() != expected:
            raise ValueError("reviewed source/runtime identity differs")


def run():
    verify_pins()
    cases=[]
    for m,fs in CONDITIONS:
        rows = [
            comparison(m,fs,60*s+a)
            for s in range(6)
            for a in (0,10,20,30,40,50)
        ]
        sectors=[]
        for sector in range(6):
            selected = [r for r in rows if r["admitted"] and int(r["angle_deg"]//60)==sector]
            sectors.append({
                "sector":sector+1,"admitted":len(selected),
                "Eq19_peak_A":max(r["Eq19_sample_peak_A"] for r in selected),
                "finite_R_peak_A":max(r["finite_R_sample_peak_A"] for r in selected),
            })
        cases.append({"m":m,"carrier_hz":fs,"rows":rows,"sectors":sectors})
    # Same port with different initial current and rotor phase: cancellation negative
    # against attributing this linear matched ripple to PM position or load.
    a=comparison(1.,5000,70)
    b=comparison(1.,5000,70,3.-2j,0.137)
    invariance=max(abs(a[k]-b[k]) for k in (
        "finite_R_sample_peak_A","Eq19_sample_peak_A","maximum_R_omission_A"
    ))
    common = [
        {r["angle_deg"]:r for r in c["rows"] if r["admitted"]} for c in cases
    ]
    keys = sorted(set(common[0]) & set(common[1]))
    matched = {key:[max(common[j][a][key] for a in keys) for j in (0,1)]
               for key in ("Eq19_sample_peak_A","finite_R_sample_peak_A")}
    return {
        "matched_m_angle_count":len(keys), "matched_m_maxima_A":matched,
        "doi":DOI,"source_url":"https://www.mdpi.com/2032-6653/14/3/64",
        "source_kind":"indexed publisher VOR; historical exact PDF not presently loaded",
        "source_note_sha256":hashlib.sha256((ROOT/SOURCE).read_bytes()).hexdigest(),
        "runner_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "runtime_pins":PINS,"conditions":cases,
        "Eq21_printed_A3_A4":"unbound; literal maximum not evaluated",
        "paired_initial_rotor_difference_reference_error_A":invariance,
        "paired_alternate_native_error_A":b["max_native_complex_pair_error_A"],
        "scope":"conditional within-one-carrier matched switched-minus-average only",
    }


if __name__ == "__main__":
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
