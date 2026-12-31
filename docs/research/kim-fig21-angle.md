# Kim/Han Fig21 source-conditioned finite-angle PVI Eq5 witness

Exact CC BY 4.0 VOR DOI 10.3390/electronics15163510, 21-page PDF
9,045,336 bytes SHA-256
345fd38cb15071fea865b29f75afbd8cddc6a41247f23628bcaf595796604d3b.
Source page 18 Fig21 text: rated-load 90rpm, 50V HF PVI, Fs/2;
applied estimated-angle errors +50°/−50° yield approximately −0.8/+0.8rad
(−/+45.84°). These are printed approximate scalars, not recovered raw
waveforms or statistical confidence. Source Eq5
`error = Ld*Lq*Δiq_est/(Ts*(Lq−Ld)*signed Vh)`, where Ts is a PWM period.
For ideal static saliency at fixed angle, the same linear output equals
`−sin(2δ)/2` when δ=estimated−actual angle; ±50° maps ∓0.492404rad and
±90° to zero. This is the ideal finite-angle behavior of the specified
linear normalization, not a universal bound for arbitrary dynamics or
the author's undocumented estimator. Do not attribute discrepancy to author
error or silently infer nonlinear remapping/PLL gains.

Source Table3 300V bus,5kHz carrier (200µs),2500Hz injection,0.7µs
deadtime entry and 7µs minimum aperture, R=.9Ω,Ld=.0094H,Lq=.0181H,
flux=.183Wb,p=4. Rated torque 2.3Nm conditional iq=2.0947A (flux-derived
torque constant); additional rated current sqrt(2)*2.97A alternative, not
identical operating condition. Actual rotor phase/speed, fundamental
steady voltage and physical dq initial currents never rotate with the
estimated offset. Only ±50V estimated d-axis injection and demodulation
frame rotate. Source-style proposed PVI compensation/measurement
half-carrier scheduling from the existing candidate MVI geometry,
both comparator polarities, 1/3µs conditional ADC splits, offset on/off,
ideal switch voltage/no real deadtime drop, no actual controller
continuation, observer, PLL, exact MVI, or recovered initial state.
No source load truth/real current trajectory is inferred.

Predeclared 384 cases: 11 offsets −90/−50/−45/−30/−10/0/+10/+30/+45/+50/+90°,
6 equally spaced actual initial electrical phases, 2 comparator conventions,
2 ADC splits (264 primary torque-equivalent cases); additional 72 no-offset
and 48 rated-current cases at fixed appropriate offsets. Each 17 alternating
carrier periods provides 16 within-run increments, keeping eight opposite
sign pairs. Native existing OEAL electrical hold with four subdivisions and
independent augmented rotating-forcing series on every hold. True endpoints,
true midpoint and true second ADC epoch, and mixed-epoch reconstructed
phase currents transformed at the corresponding midpoint or late sample.
Separate stale-increment negative: previous carrier increment with current
carrier sign, seven complete pairs (one unmatched tail omitted), 2Ts
denominator and inverted sign negative controls. No zero padding rejected
branches, no source timing fit. Invalid aperture/policy guarded. Conditional
dq vector threshold and doubled threshold guard are diagnostics, not author
hardware protection. Source current/voltage constraints/inverter loss
and PLL unknown.

Actual bounded result 384/384 full cases, 6,528 carriers, 59,976 native
subholds (each four subdivisions); 408 periods above the illustrative
rated-current vector magnitude (not measured RMS overload), no doubled guard
or sampling rejection. Max independent local error 1.41831e−14 A,
volt-second error 6.93889e−18 Vs.
Primary torque-equivalent, source-style offset on, 24 cases each:
+50° reconstructed midpoint pair-mean range [−0.4955305,−0.4953463] rad,
−50° [0.4951997,0.4955588] rad. Source approximate magnitude .8 not
reproduced. +50°/−50° 2Ts denominator halves output, stale or wrong sign
reverses; ±90° near zero (saliency ambiguity). At ±45°, finite dynamics
slightly exceed ideal magnitude .5, so ideal bound alone not claimed for
switched response. At zero, source-style offset midpoint estimate
[−0.00002609,0.00070521] rad vs no offset [0.00158966,0.00231762].
All raw source photographs/waveforms unavailable; no fitting or higher-level
control/experiment/hardware admission.

CLI private exact source, safe fresh output:
```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.kim_fig21_angle \
 /local/source.pdf --out /local/new-result.json
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.kim_fig21_angle \
 /local/source.pdf --out /local/new-result.json --verify-only
OEAL_KIM_ANGLE_RESULT=/local/new-result.json PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_kim_fig21_angle.py
```
Exact code/source pins; verifies bounded result byte identity without
overwriting, atomically links fresh output from anchored directory staging.
No raw source paths, source bytes or native waveforms written in result.
