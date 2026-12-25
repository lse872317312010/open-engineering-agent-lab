# Current/angle epoch witness (analytic/numeric, not a motor plant)

Scope: reproduce only the ideal sinc³ window alignment mechanism, using OEAL's
existing amplitude-invariant Park and inverse Park functions. Pinned integration
base `6766b588cb36595f54a763ee9731ceba48a5ebb5`.
[ADI sinc³ alignment](https://www.analog.com/en/resources/analog-dialogue/articles/optimized-sigma-delta-modulated-current-measurement-for-motor-control.html)
describes group delay and centering; [TI TIDA-010979 Fig. 3-2](https://www.ti.com/lit/ug/tiduff7a/tiduff7a.pdf#page=13)
depicts synchronized SDFM/BiSS request events, not equal sensing epochs.
TI's diagram uses 20 kHz PWM, 20 MHz/OSR 32; the 50 MHz/64 example here is
a separate synthetic comparator, not TI's device setting.

Run from repo root:

```sh
PYTHONPATH=src python experiments/frame_epoch_alignment/replay.py
```

Model: 10 A pure q sinusoid, 10 pole pairs, +7000/-7000/0 rpm,
4 V pure q request, ideal three length-64 boxcars at 50 MHz.
The kernel (189/2 input ticks centroid delay) is checked against the analytical
sinc³ response using actual weighted Park inputs. Sweep 64 initial decimation
phases × 192 opportunities at 20 kHz control, 100 kHz PWM double-update,
and 120 kHz PWM double-update. Latest completed result must have at least
1 us ideal margin before the load edge. SAR comparator is an **ideal** aperture
3.6 us before the edge, not a claimed real ADC setting.

Fixed assertions: FIR and analytic vector agreement to 1e-10 A; correctly
matched Park and voltage application d components below 1e-10; wrong ready
or load angle creates d-axis error at high speed, and a same-wrong-angle
Park/inverse Park round trip still passes. Zero-speed negative verifies that
values may match even when timestamps differ. No change to acceptance thresholds,
controller, package, existing research, or workflow.

Result: at 7000 rpm, 100 kHz double-update, sample center age 2.89–4.15 us
with the illustrative compute margin across all phases. Using the ready-time
angle yields peak apparent d current 0.1385 A; using the load angle for Park
yields 0.3042 A, with round-trip reconstruction error under 4e-15 A.
Ideal SAR referenced to the wrong load angle gives 0.2639 A.
Using the sensing angle for voltage application yields 0.1217 V unwanted
d component; matching each transform epoch removes its corresponding error.
Nine cases, 12,288 opportunities each, two local runs matched byte-for-byte.
Sign reversal/zero speed are included. This is an ideal deterministic
rotating-vector experiment with neither switching ripple, noise,
bus/mechanical dynamics, encoder internal lag, compute jitter nor actual
pwm/gate timing; no motor stability/bandwidth/SIL or hardware claim.
MATLAB executable was not present in the Dot cloud; this is standalone Python
arithmetic and uses the repository transforms, without replacing a Simulink run.
