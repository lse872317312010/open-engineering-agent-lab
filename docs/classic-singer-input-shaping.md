# Classic 7.5: Singer/Seering residual vibration, indexed journal only

Neil C. Singer and Warren P. Seering, *Preshaping Command Inputs to Reduce
System Vibration*, ASME Journal of Dynamic Systems, Measurement, and Control
112(1), 76–82 (1990), DOI https://doi.org/10.1115/1.2894142.

Public university index:
https://citeseerx.ist.psu.edu/document?doi=558e513cdf1f4f7c943978b29dcd330a14e068bd&repid=rep1&type=pdf
The indexed full journal body identifies original printed pages 76–82 and
ASME copyright footer; Eqs 1–8, Figs 2–8 and source narrative were reviewed
in this index. Direct download returned HTTP 429 and visual screenshot
was unavailable. The open MIT precursor AIM-1027 (1988) is at
https://hdl.handle.net/1721.1/6048, institutional MD5
84c7bb7976157c6ec914d400869a1f7d, but direct download returned HTTP 405.
Do not substitute the precursor or claim an exact downloaded journal PDF.
The original roster PDF gate remains pending. No commercial permission is
asserted. No original article images/source/raw recordings redistributed.

Independent arithmetic transcription: construct positive 2/3/4-impulse
sequences using binomial weights in K = exp(-πζ/sqrt(1-ζ²)) and delays at
the damped half-period. Check DC unity, ordering, damping domain, residual
complex sum at the final command epoch using existing OEAL compiler and
an independent complex exponential reference. The canonical unit-DC-gain
two-pole second-order displacement envelope has an additional
1/sqrt(1-ζ²) prefactor; retain both conventions rather than asserting exact
source plot readback.

5,409 frequency conditions, 601 frequency ratios 0.4–1.6 for each order and
damping 0, .05, .2 (assumed true and design damping matched in that sweep).
At damping .05, displacement <5% connected grid bands are
[.966,1.034], [.848,1.156], [.746,1.266]. At damping .2:
[.958,1.044], [.810,1.218], [.690,1.400]. The latter are compatible with
the approximate source narrative (roughly ±5%, ±20%, −30/+40%).
These are not a uniform guarantee over damping or recovered source plotted
points. Separate fixed design .05/variable actual damping cases retained.

12 existing OEAL RK4 time-domain synthetic canonical modal step cases at
50 Hz nominal plus held-out frequency/damping conditions, exact
piecewise-hold event boundaries. Independent post-final-step initial
conditions and decaying free envelope agree to 3.05e-10 absolute;
tail-envelope decay error <6.37e-11. These are NOT Draper Laboratory's
simulator or real actuator measurements. The article's reported 25x DRS
simulator reduction does not have recovered raw traces/model parameters,
and is not claimed as reproduced.

Independent 50/120 Hz two-mode convolution: 120 Hz first-only residual
.3882, combined near floating zero; exact mode-dependent assumption,
not a nonlinear multi-inertia robot joint. 1ms independently selected
delay quantization and reversal of damped positive weights degrade nominal
cancellation; reject wrong DC gain, coincident impulses and invalid damping.
Input sequence is a command filter, not physical impulse actuation.
Science and hardware gates remain not evaluated.

Replay in OEAL checkout:

    PYTHONPATH=src:. python -m benchmarks.classic_singer_input_shaping --out singer.json
    PYTHONPATH=src:. python -m benchmarks.classic_singer_input_shaping --out singer.json --verify-only
