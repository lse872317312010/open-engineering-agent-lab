# Wu 2026 DDCPLL and discrete current controller

DOI 10.3390/en19071660, publisher CC BY PDF, 19 pages, 3,628,194 bytes.
Acquire the exact lawful PDF and render the pinned pages 8–12 and 15
using Poppler at 140 dpi. The CLI checks the original PDF, page PNGs,
strict native paper intake and typed Eq32 anchor. No source originals
are bundled. Example:

    PYTHONPATH=src:. python -m benchmarks.wu_damped_deadbeat_pll --pdf /local/source.pdf --pages /local/pages --output /local/new.json

The result plus receipt use the existing no-overwrite publication helper.
Only the stated source aggregate and independent numerical witness are
emitted; full raw HIL data, exact flux, bus, injection aperture and
conventional controller settings are missing.

Table 1 supplies R=0.257 mΩ, Ld=0.104 mH, Lq=0.156 mH,
2 kHz control/switching model, inferred nine pole pairs from 96 Hz
and 640 rpm, γ=.25 and λ=.5. Source Eq22 repeats id and Eq24 prints
i_qd; retain these rather than treating literal as physical equations.
The denominator of Eq27 has a minus imaginary saliency factor.
The separately derived held-stationary input integral for the
Eq25 frozen-EEMF i_d+j i_q model has a plus factor. Simpson quadrature
checks that integral separately. The ratio of the omitted imaginary
term to R is already 3.66 at 3% and 12.2 at 10% rated speed.
This is a scoped approximation/sign observation, not an author error claim.

Eq28–32 averaged inductance nominal model uses one-sample command queue
and angle of issue. Twenty fixed-speed differential 1 A step cases
compare matched average, Fig7 mismatch (.7 R, 1.3 L), physical
saliency, their combination, and wrong immediate update. Actual native
plant RK4 is compared to independent matrix exponential series.
Unknown PM flux cancels from two differential electrical trajectories;
an alternate dummy flux checks cancellation. This is not absolute
current, throughput, inverter saturation, full sensorless control or
original hardware/HIL reproduction. Native envelope is 0–100% rated
speed and 100 holds per case.

Figure10 source tests were Typhoon HIL, not motor hardware. The
conventional prose 0.12 rad could mean peak-to-peak; displayed peaks
are approximately +.051 and -.060 rad. Proposed inset annotation
5e-5 rad is not independently resolved on the main plot. Approximate
speed ramp endpoints and 100 ms/div yield a conditional 75–104 ms
duration, not an author trajectory. Compare Eq15 finite-difference
recurrence and Eq19 closed form under constant electrical acceleration;
λ=.5 predicts 7.6e-5–1.06e-4 rad peak under this approximation.
The ambiguity is retained; λ=1 and λ>1 are negative cases, not valid
designs. No full scientific or hardware acceptance.
