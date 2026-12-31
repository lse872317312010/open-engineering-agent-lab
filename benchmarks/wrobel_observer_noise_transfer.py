"""Source-scoped fixed observer motor-speed noise transfer, not an author noise experiment."""
import argparse
import hashlib
import json
import math
import os
import tempfile
from pathlib import Path

import numpy as np

from experiments.track_f.wrobel import model, reference
from oeal.algorithm_model import compile_model
from oeal.paper_source import ingest_source

ROOT = Path(__file__).resolve().parents[1]
PDF_SHA = "8345b083462ffa8d2d33f2b5dea4b4e3c4914bb245d3b9cdd42b2bd6de342997"
PINS = {
    "experiments/track_f/wrobel/input.json": (
        "635f9aa20323605fe36a5c14deed90996550cc31f3902fafbc97507c13e7abcb"
    ),
    "experiments/track_f/wrobel/source.md": (
        "938eab651bfded60a23be27e12ff1544ce01c18f62b4d174ccb54d63bf600b91"
    ),
    "experiments/track_f/wrobel/model.py": (
        "2807805343bb001cf5c7d964d0fd7af2a63431fa4177371ab52461a8dea7bd14"
    ),
    "experiments/track_f/wrobel/reference.py": (
        "d22701aed56a5597f2bfe9879048df529a7bfe48e41c87e8a2b4693516a1876a"
    ),
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
AMPLITUDE = .001
FREQUENCIES = (10,100,500)
WEIGHTS = np.array([.2,.5,.3])


def digest(path):
    p=Path(path).absolute()
    if p.resolve()!=p or not p.is_file():
        raise ValueError("exact unlinked input required")
    return hashlib.sha256(p.read_bytes()).hexdigest()


def observer_states(case, harmonic):
    return [model.as_state(np.array([0.,0.,m,m])+harmonic)
            for m in case["bank_initial_pairs_pu"]]


def each_step(compiled, states, measurement, command):
    return [compiled.step(dict(wm=float(measurement),me=float(command)),state)["state"]
            for state in states]


def matrix_rows(states):
    return np.stack([model.vector(x) for x in states])


def harmonic(z, f, k, h):
    return np.linalg.solve(z*np.eye(4)-f,h*k)


def complex_values(x):
    return dict(real=x.real.tolist(),imag=x.imag.tolist())


def run_case(inputs, case, source, frequency):
    stand,h=inputs["stand"],inputs["period_s"]
    plant=model.Mechanics(stand)
    compiled=compile_model(model.specification(source,stand,case,h),source)
    # Independent dual Ackermann gain from the specified repeated pole polynomial.
    _,k,a=reference.ackermann(stand,case)
    f=np.eye(4)+h*a
    probe=compiled.step(dict(wm=0.,me=0.))["signals"]
    actual=np.array([probe[q] for q in ("q1","q3","q2","q4")])
    actual/=np.array([stand["t1_s"],stand["t2_s"],stand["tc_s"],1.])
    gain_error=float(abs(actual-k).max())
    if gain_error>1e-8:
        raise ValueError("independent gain differs")
    count=round(1/(frequency*h))
    if not math.isclose(count*frequency*h,1,abs_tol=1e-14):
        raise ValueError("coherent source-clock window required")
    z=np.exp(2j*math.pi/count)
    response=harmonic(z,f,k,h)
    # Exact periodic perturbation only. Clean observer state retains source bank initialization.
    clean=observer_states(case,np.zeros(4))
    noisy=observer_states(case,(AMPLITUDE*response).real)
    delayed=observer_states(case,(AMPLITUDE*response/z).real)
    si=plant.to_si(np.zeros(4))  # shared synthetic plant, zero load/noise physically
    delta_rows,delay_rows=[],[]
    common_error=delay_error=plant_error=blend_error=0.
    command=.05
    for n in range(count):
        base=matrix_rows(clean)
        diff=matrix_rows(noisy)-base
        stale=matrix_rows(delayed)-base
        r=(AMPLITUDE*response*z**n).real
        s=(AMPLITUDE*response*z**(n-1)).real
        common_error=max(common_error,float(abs(diff-r).max()))
        delay_error=max(delay_error,float(abs(stale-s).max()))
        blend_error=max(blend_error,float(abs(WEIGHTS@diff-r).max()))
        delta_rows.append(WEIGHTS@diff)
        delay_rows.append(WEIGHTS@stale)
        # All observers share the SAME latest native speed and same issued held command.
        # The negative delays only the injected noise, not the physical measurement epoch.
        speed=plant.from_si(si,0.)[0]
        clean=each_step(compiled,clean,speed,command)
        noisy=each_step(compiled,noisy,speed+AMPLITUDE*(z**n).real,command)
        delayed=each_step(compiled,delayed,speed+AMPLITUDE*(z**(n-1)).real,command)
        si=plant.advance(si,command,0.,h)
        actual_plant=plant.from_si(si,0.)
        exact=reference.mechanical(stand,np.zeros(4),command,(n+1)*h)
        plant_error=max(plant_error,float(abs(actual_plant-exact).max()))
    # Coherent direct demodulation of synthetic calculated differences, no source waveform.
    kernel=2/count*np.exp(-2j*np.pi*np.arange(count)/count)/AMPLITUDE
    measured=kernel@np.array(delta_rows)
    stale_measured=kernel@np.array(delay_rows)
    parity=max(float(abs(measured-response).max()),
               float(abs(stale_measured-response/z).max()))
    return dict(p_per_s=case["p_per_s"],frequency_hz=frequency,source_a=case["a"],
                sample_epoch="old-state read then same-command Euler commit",
                native_plant_intervals=count,generated_observer_updates=9*count,
                response_current_noise_per_unit=complex_values(measured),
                response_delayed_noise_per_unit=complex_values(stale_measured),
                magnitude_per_unit=abs(measured).tolist(),
                delayed_magnitude_per_unit=abs(stale_measured).tolist(),
                phase_if_mistaken_current_epoch_difference_deg=360/count,
                delayed_if_mistaken_current_epoch_complex_error=float(
                    abs(stale_measured-response).max()),
                independent_resolvent_max_error_per_unit=parity,
                common_noise_difference_max_error_pu=common_error,
                stale_noise_difference_max_error_pu=delay_error,
                static_weighted_noise_max_error_pu=blend_error,
                independent_plant_max_error_pu=plant_error,
                dual_gain_max_error_per_s=gain_error)


def run(pdf):
    if digest(pdf)!=PDF_SHA or Path(pdf).stat().st_size!=4145391:
        raise ValueError("exact source VOR differs")
    for name,expected in PINS.items():
        if digest(ROOT/name)!=expected:
            raise ValueError("reviewed source/runtime differs")
    inputs=json.loads((ROOT/"experiments/track_f/wrobel/input.json").read_bytes())
    source=ingest_source(ROOT/"experiments/track_f/wrobel/source.md",
                         citation=model.DOI,source_kind="transcription")
    cases=[run_case(inputs,inputs[key],source,frequency)
           for key in ("stand_simulation","test1") for frequency in FREQUENCIES]
    return dict(schema="oeal.wrobel-observer-noise/1",doi=model.DOI,
                source_pdf_sha256=PDF_SHA,code_sha256=digest(__file__),dependency_sha256=PINS,
                period_s=inputs["period_s"],noise_peak_pu=AMPLITUDE,
                fixed_blend_weights=WEIGHTS.tolist(),ports=["w1","w2","ms","ml"],
                native_plant_intervals=sum(x["native_plant_intervals"] for x in cases),
                generated_observer_updates=sum(x["generated_observer_updates"] for x in cases),
                conditional_stand_for_p120=True,
                scope="Synthetic additive motor-speed read perturbation. Ideal physical plant "
                "shared; p120 stand parameters only conditional, Fig4 constants unknown. "
                "Noise-only phasor initial differences, fixed common weights only; time-varying "
                "fusion weights may respond to noise and are not tested. No actual source ADC, "
                "noise spectra, Q/R/MPC controller, author measurement or hardware admission.",
                cases=cases)


def write_result(pdf,output):
    out=Path(output).absolute()
    if out.parent.resolve()!=out.parent or not out.parent.is_dir():
        raise ValueError("real existing output parent required")
    if os.path.lexists(out):
        raise FileExistsError(out)
    data=json.dumps(run(pdf),sort_keys=True,indent=2,allow_nan=False)+"\n"
    with tempfile.TemporaryDirectory(dir=out.parent) as td:
        staged=Path(td)/"result.json"
        staged.write_text(data,encoding="utf-8")
        os.link(staged,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    write_result(args.pdf,args.output)
