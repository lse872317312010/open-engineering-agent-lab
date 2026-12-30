# Kim/Han (2026) single-shunt HF injection carrier geometry

Exact DOI 10.3390/electronics15163510, Electronics 15(16), 3510,
CC BY 4.0, publisher original PDF 21 pages, 9,045,336 bytes,
SHA-256 345fd38cb15071fea865b29f75afbd8cddc6a41247f23628bcaf595796604d3b.
https://www.mdpi.com/2079-9292/15/16/3510.
Supply the exact authorized local PDF; no PDF or author data is distributed.

```sh
python -m benchmarks.kim_single_shunt_hfi /local/source.pdf /local/new-result.json
```

Source strict intake accepted 21 pages. Source p14 Eq14 visibly contains
sqrt(Vh² − Vq), not sqrt(Vh² − Vq²). Compiling the literal radicand
rejects mixed dimensions; compile the squared independent candidate's
radicand and apply its square root externally (compiler integer powers).
This is a candidate and not an author error claim or silent correction.
Eq13 has the actual/reference amplitude ratio; with Table3 300V bus,
5kHz, Tmin=7us, half-period comparator slope 3V/us, minimum q-axis
12.124356V. At 50V actual/reference, numerical literal norm 50.305942V
vs candidate 50V. 9 of 27 amplitude/rotation combinations below Tmin
when actual/reference<1; these are an independent conditional geometry
counterexample to unconditional wording, not reported author conditions.

Source Eq7/8 PVI and Eq11/12 RVI specify one compensation and one
measurement half-carrier; source Eq9 uses max-offset, Eq10 first late
sampling. This witness uses the exact source Table3 90rpm operating speed,
300V/5kHz/0.7us deadtime entry/7us Tmin, Ld=9.4mH Lq=18.1mH R=.9ohm
flux=.183Wb 4 pole pairs. The source does not give ADC time separately.
Use 1/3us assumed ADC times within the 7us aggregate aperture, ideal
switch states and no actual deadtime voltage correction. Native source
conditional one-period electrical replay at constant 90rpm, 0/50/100%
of peak rated RMS current; fundamental steady voltage computed for
id=0, iq=peak; no speed/position or current closed-loop control.
PVI selected sector min vector at fixed six rotor-aligned angles rather
than claiming the author's exact MVI sector-selection logic; RVI three
rotations, 50V and 12 independent rotor angles. No source voltage
clamping; nonfeasible half-carrier or aperture rejected. Two explicit
voltage-conserving comparator/threshold conventions kept because
source Fig13 has first longer active vector and V7 near carrier peak,
whereas conventional high-side-below comparator with positive pole
refs starts from V0 and first shorter active vector at these rotations.
Above-comparator uses inverted pole threshold; neither is assumed to be
author firmware. Offsetting all thresholds does not alter ideal
half-period voltage integral. Independent Table2/KCL solve plus direct
equations via solve_ivp check native trajectory.

Final result 1,512 completed conditional single-period cases,
13,896 subholds, native independent current maximum 5.62e-13A,
same-epoch KCL 8.89e-16A, volt-second 3.47e-18Vs, compiler parity zero.
Mean max-phase mixed-epoch errors: PVI center offset moves samples from
about 148/155us to 105/112us relative to 100us carrier peak, but center
current error .150750→.159471A, not universal correction. RVI
first-long comparator with offset: late first sample vs early changes
spacing 46.131→7us, midpoint error .452775→.713071A (worsens), later
sample epoch error .703554→.072312A (improves). First-short comparator
has 46.131us spacing unchanged; no inferred source convention. Compare
separate epochs, never label later sample progress as mid-point fidelity.

Source Fig5/10 simulation 43°→.006° PVI, Fig7/15 39°→.6° RVI and
Fig21 ±50° injection/∓.8rad displayed errors retained as contextual
source facts only. No demodulation/filter/PLL gains, original time traces,
actual ADC split, exact sampling and reference time identity known.
Not source numerical reproduction of angle errors, no author hardware,
and no full scientific acceptance. No Simulink execution.
