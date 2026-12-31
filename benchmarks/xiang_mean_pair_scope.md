# Xiang fixed24: Fig10/11 simulation source means and conditional coupling

DOI 10.3390/electronics15122722, [VOR](https://www.mdpi.com/2079-9292/15/12/2722),
exact CC BY 4.0 PDF SHA 8ec57927f34a4438a2e17e6e24d6bc0b8de6c93401beae561e48d45f96099833.
Page 13, independent vector path calibration for Fig10 and Fig11, PyMuPDF
1.26.6. Existing source Fig13/14 and Fig15–20 evidence remains separate.

Source 1000rpm, 5 V/200Hz injection, 10kHz sampling, 1000-sample FIFO,
first result after 0.1s. Encoder control to 2s, sensorless thereafter.
Printed means on 1.5–2s and 3.5–4s: R 1.983→1.981Ω and L
1.216→1.221mH. Eq9/10 cancel a common nonzero cosine only if the same
projection applies to both quantities without phase change. The
source-reported observer error ~0.3rad is not an assertion of the
actual encoder-stage Park angle; visible observer-error mean is near
0.279rad in both selected intervals.

Plot time-coordinate integrals of red line segments, no raw vertex
export. Tick ordinates and unit scales from reviewed page geometry;
1pt line width, use ±0.5pt and ±1pt centerline guard hypotheses, not
physical sample uncertainties. The R plotted time means overlap
printed-rounded means at both guards; L central display means
(about 1.2374/1.2359mH) do not overlap at ±0.5pt but do at ±1pt.
No conclusion of source error: plotting, mean window or reference
series semantics are unknown; display time integral is not the
author's sample mean. Same original page and exact PDF; no prior
waveform rerun.

The ratio of equivalent complex numbers R+j(2π200)L constructed from
printed mean pairs has magnitude 1.0009022 and phase 0.00247343rad.
Enumerate exact rounded rectangle corners (each printed quantity
±0.0005 in its unit). Equivalent timing contrast 1.458–2.479µs
versus one sample 100µs (phase .125664rad). No latency estimate,
raw phasor ratio, cause, or source timing inference.

Conditional Table1 isotropic perturbation at prescribed 1000rpm with
constant angle 0/0.3rad; exact PM cancellation (printed 1.2Wb would
require nominal 502.65V q back-EMF; bus unknown). Let beta and gamma be
fractions of ideal d, q cross-term cancellation in the fixed estimated
frame, R+jΩL=Z. Independent 2x2 solution and scalar
Z+(1−beta)(1−gamma)(ωeL)^2/Z agree. Correct d cancellation or exact
q cancellation gives 2Ω/1.2mH; omission of both gives
2.080543Ω/1.151674mH; incorrect d sign with q uncancelled
2.161086Ω/1.103348mH. These remain unchanged with constant angle
under isotropic/ideal PM conditions, not proof for time-varying
estimation, saliency, unknown observer decoupling or sampled PWM.
Ten new continuous sinusoidal 100µs native current intervals (160
RK4 steps), initialized at analytical periodic state, endpoint
parity under 1e-8A. No controller or plant trajectory reproduction,
training, prior simulation replay or hardware claim.

Run: `PYTHONPATH=src:. python -m benchmarks.xiang_mean_pair_scope /authorized/source.pdf`
