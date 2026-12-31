# Liu fixed24 Test2 full-history averaged native FOC

DOI 10.3390/en17122974, exact CC BY 4.0 publisher version of record,
18 pages, 3,120,671 bytes, SHA256
f012e54bd0bfa442a9ab14e9d763180f1430d5ed633da275f14b12cc99b67064.
Existing Test1 and Test4 full-history, Test2–4 source display and Track E
local event evidence are untouched. The Track E extended function is reused
unchanged, but this separately executes the previously missing full Test2
0–10 s history only. Source §4 Test2: 360-degree sinusoidal reference,
5 s period, 0→3 Nm load at 8 s, J×3, ψ×1.1, B×6. Source Table5
CTA/standard/modified peak 6.85/6.44/5.71°, settling 1.35/.88/.65 s,
±0.1° error band. Printed rounding ±.005 in respective units. Source
sampling 5 µs; separate PWM 10 kHz, DC bus 300 V and nominal current PI
bandwidth 500 Hz. Native averaged FOC updates command and integrates every
5 µs, not proof of the actual author PWM issue/actuation clock, sampling
aperture or switching simulation. Exact switching/PI implementation and
current/voltage limitation unknown. No source timing inferred or parameter fit.

Use source Eq8 measured iq observer (not Fig2 command), native PI and
average SVPWM, stationary voltage hold, native RK4 and original
source-transcribed CTA/STA coefficients. All zero initialization.
No 4 A amplitude cap imposed. Counts use native dq magnitude >4 A;
the nameplate peak versus RMS convention is unspecified. Counts are retained,
without inference of the source overload/protection. Source Table3 modified
a4=50 violates stated sufficient bound a4>2*a2²=1800; ideal load step
does not meet bounded derivative assumption. This source theorem caveat
does not establish empirical failure. Compare native full 8–10 s suffix,
not permanent settling or a recovered source metric implementation.

A serial-only full-grid metric tap returns the exact same original digest
packer bytes unchanged, checks 2M contiguous indices per controller,
separately calculates window peak and last excursion relative to load
event, and verifies equality to the original native runner. The retained
contiguous states independently check stationary flux, momentum,
angle/speed, PI/back-calculation, CTA/observer Euler updates and load
epoch, all zero initialization. These independent sampled balances are
not a second full integration; omitted states have only original full-grid
digest. No native raw output or source reproduction/hardware admission.

Run separate atomic results (never overwrite, each controller independently
resumable if no artifact/process is present):
```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.liu_source_test2 \
 --pdf /authorized/exact.pdf --controller cta --output /private/fresh-cta.json
# standard and modified separate; --reviewed-sha <SHA256> only validates
# existing frozen bytes and identity; it does not re-run a full integration.
OEAL_LIU_TEST2_PDF=/authorized/exact.pdf PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_liu_source_test2.py
```
No raw paper, source data, images or native trace publication.

## Reviewed exact results

All three branches executed independently, each 2,000,000 native periods
(400,000 post-step samples), total 6M. Actual peak/settling:
CTA 6.920952867° / 1.354485s; standard 6.494845738° / .876805s;
modified 5.952227385° / .545445s. Two of three settling values round
to the source printed precision; no peaks do. All relative rankings agree,
not matching source complete original simulation. The modified branch
is faster but its numerical discrepancy remains.

Existing exact reviewed Test2–4 display aggregate SHA
57a720b1919bbf9c1078481572cae19a5642689565045b3e7741792610ee055c,
recovered without new source-vector decoding. At narrow .35 PDF-point
aperture all three peaks miss; at wide .60 CTA and standard overlap
6.79030–6.93295° / 6.36947–6.51213°; modified misses
5.64907–5.79173°. Native CTA and standard settling inside both source
display guard intervals; modified .545445s below even wide .599703–.705842s.
Source display intervals conditional, not statistical confidence intervals.

Peak current 3.784632/3.789204/3.790163 A; zero ticks with dq magnitude >4 A
for all three. Each native branch has 138 voltage-limit ticks (reported,
not evidence source actual protection). 240 contiguous sample pairs per
branch and 743 sparse retained rows independently checked, maximum residual
1.734e−7 for angle-rate, stationary flux ≤5.447e−8 V, momentum ≤3.840e−8 Nm.
No independent whole-trace replay, no author raw samples or hardware.

Exact frozen branches SHA256:
- CTA c63ffe6a45d7a3ae8951053d00f1ce97ff13f593c96dc25b53777f862880d84c
- standard 35d83f7dc91f5442a8320d971dbf7b6b9cb02b3c16fc98a5a5794dc528116eae
- modified 7021702251a57df27e47335e2137ec7ea73ff3fa0063ab976f1cd3a94b8a8fd1

For actual-result unit tests, set OEAL_LIU_TEST2_CTA,
OEAL_LIU_TEST2_STANDARD and OEAL_LIU_TEST2_MODIFIED to the three local
frozen result files in addition to OEAL_LIU_TEST2_PDF. The reviewed SHA
flag validates exact receipt identity and scope, not a numerical rerun.
