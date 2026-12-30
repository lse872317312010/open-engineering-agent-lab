# Cui 2026 harmonic-window, source-display and conditional current-port audit

Junguo Cui, Kunchen Hu, Fuyuan Li, Yu Liu, Jianqing Gao, Hesong Wang,
Yang Yu, Junchi Zhang, Xiyue Duan and Zilong Yang, *Study on Torque
Ripple Suppression in Low-Speed Permanent Magnet Synchronous Motors
Using the Current Averaging Method and Harmonic Voltage Injection*,
Actuators 15(7), 356 (23 June 2026), DOI https://doi.org/10.3390/act15070356.
The exact 25-page, 18,474,168-byte version-of-record PDF was obtained from
the official public publisher asset (CC BY 4.0):

https://mdpi-res.com/d_attachment/actuators/actuators-15-00356/article_deploy/actuators-15-00356.pdf

SHA-256 `4e0964fc10d83fda7812424556103f7e804de308c639d5cae3630b3e1279790c`.
Operator-local PDF and source pixels only. No source image, waveform, raw
data or author implementation is bundled. No source outreach. Optional
PyMuPDF and NumPy decode the exact local source; independent component
checks reuse OEAL compiler, transforms and native PMSM derivative.

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_cui_harmonics --pdf /authorized/article.pdf --output /local/result.json
```

Set OEAL_CUI_PDF to the exact operator-local file for optional source test.

## Exact source evidence and limitations

* Table 3: R=.53 Ω, L=.65 mH, ψ=1.6 Vs, p=7, J=.3 kg m²;
  iron loss Rc=5.22321+.13247n Ω with source n convention. Table 4:
  PWM period 100 µs, dead time5 µs, 560 V DC link, device drops2 V. Source
  simulation200 rpm, 1000 Nm and fundamental 23.3 Hz. ADC/current-control
  timing, actual fuzzy parameters/initial PI gains and raw data absent.
  This benchmark uses the PWM period as an explicitly assumed ADC clock,
  not an observed one, and leaves iron loss, nonlinear inverter and
  full controller out of its native electrical-port model.
* Fig.6 actual RGB source xref320, page11. Its seven bounded bell curves
  disagree with the positive exponent in exact printed Eq21. Central green
  at offsets 0,.5,1 gives visible intervals [.9906,1.0084], [.4525,.5402],
  [.0439,.0763] with stroke/calibration aperture. Illustrative width .6
  with negative exponent yields1,.49935,.06218; positive exponent gives
  1,2.0026,16.0832. The width is assumed, not an inferred exact author
  parameter. This diagnoses an equation/display mismatch, not correction
  of the author's real implementation or fuzzy PI performance.
* Fig.21 actual source FFT xref505, page21, six bar intervals:
  before fifth [.30385,.31204], seventh [.09582,.10401] vs narrative
  .31/.12; after fifth [.05162,.05995], seventh [.03497,.04330] vs .06/.04.
  Rounded after values are consistent; before seventh is outside
  reasonable two-decimal rounding. Bar center frequency apertures based on
  visible 50/100/150/200 ticks (broad 7.1–7.3 px/Hz) and ±3 pixels place
  the fundamental at ~27–29 Hz, fifth ~119–124 Hz, seventh ~165–171 Hz
  versus nominal 23.333/116.667/163.333. A one-bin indexing displacement
  is plausible, but actual FFT window/bin definition and measured raw
  current are unavailable. No spectral reprocessing or raw FFT claim.
* Fig.22–23 xrefs507/509 (pages21/22) display **after** compensation traces.
  Red torque display minimum [968.10,970.15] Nm and max
  [1030.36,1032.41] Nm vs text952.1/1029.5; red speed min
  [196.967,197.1] rpm and max [203.3667,203.5] rpm vs text197.25/203.38.
  These visible stroke extrema with ±4 pixels are not discrete sample
  extrema or confidence intervals. Figure/text discrepancy retained;
  smoothing/selection/rounding cannot be verified without raw data.
  Source uses one-second sample interval over one minute, hence at
  nominal 140 Hz sixth-order torque and 1 Hz sampling there is exactly
  zero alias frequency (within floating arithmetic). A conditional 100 Nm
  sine at140 Hz is invisible at 61 integer sample times to <7e−10 Nm
  despite 200 Nm true peak-to-peak. Therefore sparse source telemetry
  cannot independently establish high-frequency instantaneous torque
  ripple. It may reflect slow envelope/averaged quantities or aliasing;
  no anti-alias/filter/telemetry semantics supplied.
  From text extrema, nominal-denominator peak-to-peak reductions are
  38.3267% torque and37.1926% speed, whereas reductions from rounded
  coefficients .126→.077 and .049→.031 yield the source38.89/36.74%.
  This does not establish how underlying raw ripple coefficients were
  normalized. The Conclusions simultaneously describe prototype load
  experiments and state verification was only simulation with future
  physical validation; keep both source statements unresolved.

## Conditional native and causal algorithm verification

* Eq16 fundamental-period causal average of rotating harmonic currents:
  20 declared cases, 40 compiler equations evaluated. Native Clarke/Park
  against independent finite geometric sum (max error <1.9e−14 A).
  5th negative sequence and 7th positive. At200 rpm, exact fractional
  last interval 428.571 samples yields ~.00147/.00155 A errors against
  ideal harmonic phasors; rounding429 samples ~.05885/.06037 A;
  10%-wrong window ~2.70/2.80 A; wrong positive fifth frame ~5.00 A;
  one-tick stale angle ~.366/.205 A. One-sixth-period shortcut cancels
  the restricted ideal 1,-5,+7 spectrum but **not generally**; unbalanced
  1 A negative-sequence fundamental yields .40884/.20121 A with shortened
  window versus .00147/.00155 A for full period. Fractional oldest left-held
  sample is only conditional discrete implementation, no original
  integrator, PWM/ADC sync, variable-speed window or fuzzy controller.
* Eq17/18 signed cross terms mapped to independently specified harmonic
  current phasors, not author PI output units: source expression multiplies
  PI outputs by R and ±hωL, but units/complete author gains unavailable.
  Native fixed mechanical speed, source R/L/ψ/p/J, no iron-loss branch,
  synthetic 5 A/2 A harmonic components, conditional ideal torque
  fundamental 1000/(1.5pψ) A. Four 900-hold cases, 4 RK4 substeps per
  hold =14,400 native derivative substeps, independent exact complex
  current recurrence at the same held rotor voltage max difference
  <9e−9 A. Target-current RMS .003469 A matched sequence/operator,
  6.688505 with wrong fifth sign,3.725395 omitting harmonic coupling,
  .475472 with one-period stale command. Peak conditional average dq
  voltage <270 V; no actual inverter switching, voltage headroom,
  controller loop or hardware admission from the synthetic fixture.
* The source's original Table3/4 simulation and Section5.3 experimental
  current spectrum and sparse telemetry are context; no raw author
  waveforms or original controller numerical/hardware acceptance.

All negative observations, clock/coordinate ambiguity and source limitations
remain visible. No full scientific or independent hardware claim.
