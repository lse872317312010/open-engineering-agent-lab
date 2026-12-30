# Fixed24 Sun Fig9 speed display and separate conditional mechanical impulse

Existing DOI 10.1109/TIE.2025.3552258, IEEE TIE 72(10),9866–9875.
Exact owner-provided private issue PDF 6,566,355B SHA
9e562b6b8589a6cb19a5e3810696e619e611f8c278230b65d8c9c73399258d17.
No raw source, figure, digitized waveform or article text bundled. This
supplements existing private Fig7/8/10/11/12 published metric/geometry audit
and fixed-speed ESO handoff; does not replace their source math entry.
Exact PDF page6/7 PyMuPDF 3× RGB render1782×2376×3 hashes
1a754c4dfbbfcee94ab2ffcaa4201569d02afeff52597a579df0a5ae5212f19f,
9c153795787ee0f382fd0241e53b3a6ed25c859bf991e8200a031623f2c62ab3.

## Source display and timing limits

Fig9 main plot axis time0–.6s, speed340–460rpm, four methods visually
overlap near400. Aggregate colored-pixel selected rectangles (exclude
legend, inset, arrows), color contrast max−min>35 and min<210, calibrated
time x0≈286±1.5px and805..810px/s, speed y400≈299±1.5px and1.60..1.65
px/rpm with ±1.5px ink localization. Pre source display397.5..403.125rpm,
event391.875..402.5rpm, late397.5..403.125rpm. Deepest downward colored
ink event time .296296..306832s; relative sag3.63636..9.375rpm (common
zero cancels). Separate selected x intervals at .310..325 and .335..350s
show return towards400; no claimed actual recovery threshold or method
ranking. These are uncertain aggregate display bounds, not source raw
minimum samples, confidence intervals or measured dynamic scores.

**No visible 800rpm step.** Fig9 prose says second speed-reference increase
3–3.05s, outside the displayed .6s. Fig7 prose separately states source
reference0→400 in0–.05s then400→800 reference .3–.305s under10Nm load.
Fig8 states reference0→400 then held, a10→13Nm load step at .3s. Fig9 does
not explicitly identify its event as that Fig8 load step. Earlier Fig7/8
figure geometry audit found matching displayed geometry; do not infer raw
identity, original error, or same time-aligned speed/current data. Fig7
q-current display scale cannot resolve hidden sample extremes within a
5ms reference transition (only ~2.5px horizontal), and Fig9 cannot bind
Fig7 or Fig8 q current to its speed. No source q/speed fusion, no source
rotor tracking rejection and no inferred source speed-controller gains.

## Separate physical calculations

Table I source p16,R=.3Ω,L=.29mH,ψ=.1Wb,J=.02kgm²,Vdc311V,4kW/1000rpm;
source sampling 10kHz. Under amplitude-invariant surface PMSM model and
zero unreported friction, Kt=1.5 pψ=2.4Nm/A. If actual speed endpoints
followed the Fig7 **reference** ramps exactly under 10Nm, mean mechanical
torque required from JΔω/Δt+10 is26.755/177.552Nm and mean q current
11.148/73.980A. Constant-acceleration candidate at ramp endpoint has
steady dq voltage norm70.398/158.860V, below conditional linear circle
179.556V, but current slew/voltage dynamics/ratings not proven: this is
not an attainable control guarantee or Fig7 actual speed/current claim.
The source display of q is not used as a certified physical current bound.

If and only if Fig9 sag were due to a constant 3Nm step (Fig8 condition),
the observed sag corresponds to integrated torque deficit0.007616..0.019635
Nms. Equivalent no-response delay2.539..6.545ms is **not** identified
control or PWM latency; many torque histories yield same impulse. A
conditional ideal first-order current correction has L/R=.966667ms
equivalent deficit before reaching new current. Subtract this model
area from the hypothetical no-response interval and round outward to
100µs ticks15..56. This merely creates predeclared conditional delay
brackets, no estimate of author latency or fit to source history.

## Native free-shaft conditional torque oracle

Separate source Fig8 load-step hypothesis: initialize exactly 400rpm
and iq=10/Kt, id=0; switch applied load to13Nm. 10kHz sample-held **q
target** (not applied PWM voltage): delay 0/1/15/56/600 ticks before
raising ideal target from10/Kt to13/Kt. Continuously updated ideal
decoupling terminal voltages vd=−ωe L iq, vq=R iq_target+ωe(L id+ψ)
at native RK4 stage states. This is an explicit oracle, not actual
sampled voltage hold, author MPCC/MFPCC/ESO or speed PI. Independent
exact first-order RL and analytic mechanical speed/angle integral
reference. Ideal terminal voltage checked against linear circle, no
silent clipping; all five cases finite and below179.556V. No unreported
friction, no independent hardware conditions. 5×600=3000 target ticks,
12000 RK4 substeps. Exact current/speed reference max ≤1.751e−9A and
2.039e−10rad/s respectively. Native torque correction yields final sag
1.38465/1.52789/3.53324/9.40606/85.94367rpm; model 15–56 delay results
straddle observed display **as constructed brackets**, not source
reproduction/admission. Torque matching alone does not restore the lost
speed; no branch has added speed feedback or reproduces Fig9 recovery.
Positive net torque impulse would be needed to regain speed. No author
latency inference, source experiment equivalence or error claim.

Run with private local source:
    PYTHONPATH=src:. python -m benchmarks.sun_fig9_speed_impulse --pdf /authorized/Improved_Mode.pdf --output /local/result.json

Optional --pages /authorized/local-render contains exact page-6.rgb and
page-7.rgb, allows actual minimal replay without decoder. Exact PDF identity
remains mandatory, no export or redistribution. Existing native plant and
safe two-file publication reused; local deterministic receipt/core pins.
Tests without exact source explicitly skip source extraction only.
