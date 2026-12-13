# Test results: a DOB/impedance combination is conditional

A DOB and an impedance controller can be composed **in this synthetic model**
when the impedance has a single owner, the rejected and preserved torques
are distinguishable, and the compensation uses matched sign/filter/epoch.
The linked [frozen contract](dob-impedance-edge-contract.md) also defines
conditions that must stay red. This is not an installed observer or a second
joint controller. The native section reuses the repo's mechanical model and
RK4 step; no new runtime path.

| Compensation | External step deflection | 20 Hz external admittance / baseline (magnitude) | Worst complex deviation, five frequencies | Rejects internal DC and preserves external response? |
|:--|--:|--:|--:|:--|
| None | 0.050 rad | 1.000 | 0 | No, no internal rejection |
| Blind filtered total | 0.010 rad | 0.932 | 79.38% | No, too stiff in DC |
| Matched, independent contact oracle | 0.050 rad | 1.000 | 0 | Yes in this model and band |
| Raw contact subtracted from filtered total | 0.050 rad | 1.713 | 78.46% | No, DC conceals dynamic error |
| Matched filters, 2 ms late contact | 0.050 rad | 0.928 | 7.76% | No at a 5% complex gate |

The blind model cannot distinguish a hidden internal torque and a contact
torque from their identical measured motion at the same additive port.
An exact external signal is still insufficient if its filtering is not
matched. In the 20 Hz case, subtracting raw contact after the filter
effectively adds part of the contact back at the actuator; this is why
the ratio exceeds one. The numerical admittances match exact expressions
for the specified ideal Q filter, not the response of a real observer.

**Native sensor-location negative control.** With only a motor torque input
in the existing P6 model and zero link load, the shaft signal reaches
0.118 N·m. With only 0.6 N·m link forcing the shaft-minus-contact difference
reaches 1.056 N·m. Using known link inertia and modeled friction plus **offline**
centered velocity differences, peak reconstruction errors are below
3.1e−5 N·m at the 100 µs step and below 7.7e−6 N·m at 50 µs. A separate +10%
inertia mutation increases the worst error to about 0.107 N·m. This verifies
the model port balance with known dynamics. It does not qualify shaft strain
as external contact truth or show that link acceleration is measurable with
sufficient quality in the actual joint.

```sh
python -m pip install numpy==2.2.6
PYTHONPATH=src python -m unittest discover -s tests -p test_dob_impedance_edge.py -v
PYTHONPATH=src python -m benchmarks.dob_impedance_edge --output outputs/dob
```

The output includes two step traces, the representative 20 Hz impedance
trace, four native port traces, individual gate decisions and SHA-256 hashes.
All cases are synthetic. Contact with a dynamic environment, passivity,
sampling noise, saturation, stability across parameter uncertainty and
physical sensor validity remain separate acceptance tasks.
