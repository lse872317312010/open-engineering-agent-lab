# Hsu observer phase-delay and magnitude-optimum PI — conditional benchmark

Source: Chih-Jung Hsu, Yi-Cheng Zhuo, Zhao-Hong Qiu, Yen-Shin Lai,
*An Auto Bandwidth Boost Tuning Method of Current Control for Servo Motor Drives
Considering Time Delay*, IEEE Access 13 (2025), 160103–160124,
DOI [10.1109/ACCESS.2025.3609303](https://doi.org/10.1109/ACCESS.2025.3609303).
Published September 12, 2025. [Publisher indexed PDF text](https://ieeexplore.ieee.org/stampPDF/getPDF.jsp?arnumber=11162538#page=1)
was readable, including equations and tables; the PDF bytes and original page render
were not available. This is **not** paper acceptance or a hardware measurement.

Run from the repository root:
```sh
PYTHONPATH=src:. python -m benchmarks.reproduce_hsu_fft_delay --pwm-hz 10000 --output hsu-10.json
PYTHONPATH=src:. python -m benchmarks.reproduce_hsu_fft_delay --pwm-hz 30000 --output hsu-30.json
PYTHONPATH=src:. python -m unittest discover -s tests -p test_hsu_fft_delay.py
```

Scope:
- Source Table 1: 400 W SPMSM, R=1.875 Ω, L=7.65 mH, flux=0.0866 Wb, 8 poles.
  Eq. 10 and Fig. 8: asymmetric 2x sample/load, 10/30 kHz PWM,
  50/16.667 us sample period, one sample processing and half-period PWM equivalent.
  Eq. 9 body uses 20 MHz modulator and 64 decimation, giving 4.8 us;
  the extracted Table 8 instead labels 20 kHz (4.8 ms), rejected by the timing guard.
- Eq. 27–30, 35–37: ZOH observer, updated observer integral. At zero speed, back EMF
  and cross coupling vanish, consistent with controller tuning in Section II-B.
  Source observer 5/6 kHz. This is an averaged stationary-hold projection using
  existing OEAL native electrical integration, not PLECS switching, a Simulink replay,
  the actual sinc-cubed filter, rotating-frame hardware validation, or PWM dead-time.
  Sensed current is the exact prior scalar state advanced to the 4.8 us delayed epoch.
  Current applied-voltage and stale-voltage branches are both explicit.
  Synthetic PI uses updated integral; 0.1 A per coherent tone, no inferred raw amplitude.
  300 V bus gives an assumed linear modulation voltage bound; no clipping is
  emulated. Infeasible output or unstable model is withheld rather than saturated.
- Exact scalar-hold reference is independently checked against native RK4 states,
  and sampled-model frequency response against native-run FFT. First crossings for
  physical, sensed, and observer current are separate. Neither a phase crossing nor
  a magnitude crossing substitutes for the other.
- Source uses Eq.45 phase lead / (360*f) in seconds; indexed Eq.47 appears reciprocal,
  which is dimensionally inconsistent. Eq.49–50 subtract compensated delay and
  retune Kp=L/[2*(Tassume−Tcomp)]. Source Table 4/5 frequency lines correspond to
  exact bins (7/256 at 20 kHz; 9/1024 at 60 kHz), despite text stating 500 Hz.
  This test explicitly chooses coherent 546.875/527.34375 Hz, respectively, and uses
  4 harmonics. It rejects a declared noncoherent tone rather than silently replacing it.
- Delay sign, weak lines, finite/positive units and timing, Nyquist, safe principal
  phase domain, per-line delay spread, positive revised delay, and unstable poles are
  checked. A prior valid physical bound on the *actual* delay, accurate signal epochs,
  and true coherent excitation are essential: no FFT can uniquely detect every
  aliased delay or recover wrong timestamps. A small reported residual is not proof
  of those assumptions. The 10%-of-assumed-delay spread guard is an explicit
  fixture policy, not an author setting.
- Source hardware −90° bandwidth reported as 1484→2175 Hz and 4674→6710 Hz,
  with 10/30 kHz PWM respectively, using PSM1735. These are not re-labeled as
  −3 dB or claimed reproduced here. Source complete conditions/records and
  independent hardware checks remain pending. No author raw acquisition or
  full scientific/hardware acceptance is claimed.
- Additional extraction discrepancies: Eq.42 does not algebraically follow from
  Eq.39–41 (phase margin should be 90−(90/π)*Tactual/Tassume); Eq.32 appears to
  use 1−ζ instead of a Γhat/Γ ratio from the Eq.36–37 recurrence. Because original
  page render was inaccessible, treat both as extraction/source ambiguities, not
  proven author errors. The benchmark uses the recurrence, not Eq.32 or Eq.42.

The benchmark is offline and does not contact any external service or require
SciPy, additional dependencies, or a new plant solver. It is not a firmware
commissioning utility.
