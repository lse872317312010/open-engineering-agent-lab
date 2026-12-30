# Motor 1 Fig.8/9 standstill identification, conditional native closure

[Electronics 2024 13 699](https://www.mdpi.com/2079-9292/13/4/699),
DOI 10.3390/electronics13040699, exact CC BY 4.0 publisher PDF 17 pages
2,373,937 bytes SHA256 bf2a3da6c81d6299ed23a45bb5883139721e6dc25e6961dbaeb45fedca948d8b.
Source Eqs.1–3,8–13; Table1 and pp.9–10. Source clock 100 µs,
Motor1 nominal R=.78Ω, Ld24.1mH, Lq47.1mH, PM .424Wb, 3 pole pairs.
Fig8 explicitly 40V DC and measured locked rotor; text −1/−2A;
Fig8 graph read 0–4s zero,4–9s −1A,9–14s −2A,14–15s zero.
Reported R=.84Ω, lumped distortion .454V, Ld26.24mH are fitted/estimated
source numbers, not independent physical plant truth. Fig9 text 0.5A,
caption 1A, actual marker maximum .4722A, 100Hz. Fig9 voltage bus not
separately specified; transfer 40V as conditional same bench choice.
Source marker at .0148s current +.0022A, U*d −9.598V, descending sine.
No original PI coefficients, precise PWM/sensor timing, author raw waves,
rotor angle Fig8 or polarity/channel calibration available.

Native locked electrical projection uses PMSM RHS and OEAL RK4, available
current PI and radial limiter 40/sqrt(3), nominal gains pole-cancellation
bandwidth 500Hz chosen independently as an engineering fixture, not
author identification. Dummy inertia unused; lock speed/angle=0,
no actual mechanical setup. Source Eq2 at theta=0, pure d-axis, gives
Dd=±4 and exact zero Dd=0 per Eq3. Compare source literal terminal
u*=command plus Dd*.454 and opposing signed branch −Dd*.454, no inferred
hardware sign, zero-order held error across full period. Current PI
integrates its own issued command; a distinct one-tick command lag in
sine branch is not recovered author PWM. Native local flow checked against
independent exact scalar R–L flow and scalar PI/backcalculation.

Exact PDF rendered page9 at 300dpi via Poppler; Figure8(b) calibrated
chart frame x1402–2204,y1603–1937 and ±40V, blue ink extraction interior
5–8s,10–13s using blue dominance thresholds15,30,50 and ±2 pixels each ink
and axis anchors; 95% coverage required. Conservative displayed plateau
envelopes −1A [−3.8323,−1.4371]V, −2A [−4.7904,−2.3952]V, not raw samples.
Literal positive signed coefficient produces +.976/+ .136V, outside both
guards; opposing −.454 produces −2.656/−3.496V, inside both; nominal R/L
opposing −2.596/−3.376V also inside, so cannot identify R or L from image.
Pure d current at arbitrary angle does not imply same magnitude Dd,
but ideal transform makes Dd sign follow current; exact source angle/gain
and measured channel sign remain unknown. Not an author error conclusion.

Three actual full 15s pulse cases, and five sine cases warm 0.2s and retain
four 100Hz cycles. Source Fig9 printed calculation with 3.14 gives
26.2425mH; exact pi + small R term 26.23545mH under literal coefficient.
Opposing signed coefficient gives 38.4771mH at same marked point.
Both source IDs and nominal values are separate tested assumptions.
The native waveform fundamental (not fitted to source) differs from source
observed .4722A: opposing .46208A, delayed .46814A, literal .52106A,
caption1A .95419A. At measured downward zero, the Fourier slope approximation
can be wrong even with known terminal voltage: opposing branch
15.399mH vs assumed26.24mH. Finite-difference current slope gives ~26.282
mH (small finite-step bias); exact R–L held-flow inverse recovers input
L to numerical precision using known true terminal voltage and R.
That is internal consistency, not independent author parameter recovery.
Unknown current/voltage sampling and signed nonlinear correction are real
identification gates. No full scientific/hardware claim.

Three ×150000 plus five ×2400 =462000 actual native periods. Each full
trace digest includes every computed row; sparse pulse rows retain 100ms
grid plus steps ±20 ticks and endpoint, sine rows retain actual final
400 periods. Omitted rows cannot be audited without full repeat.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.mtpa_standstill_id \
 --source-pdf /authorized/paper.pdf --out /private/fresh-folder
OEAL_MTPA_PDF=/authorized/paper.pdf PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_mtpa_standstill_id.py
```

Normal NumPy, optional Pillow/Poppler for exact source aperture; no source
PDF or page image redistribution. No online calls in benchmark. Exact
source digest/native core pin checked before rendering.
