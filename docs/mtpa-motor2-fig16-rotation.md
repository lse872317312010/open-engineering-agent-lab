# Motor2 MTPA rotating torque display (existing fixed24 paper)

DOI 10.3390/electronics13040699, exact CC BY 4.0 publisher VOR 17p,
2,373,937 bytes SHA bf2a3da6c81d6299ed23a45bb5883139721e6dc25e6961dbaeb45fedca948d8b.
Fig16(a–c), printed p14, original embedded RGB xrefs188/189/190 pinned.
Rotating torque-transducer charts distinct from prior Fig14/15 stationary
reference trajectories and standstill scale measurement. Source Table1
rated 400rpm/4A are NOT the measured rotating condition; actual operating
speed, temperature, "Is" convention, inverter/torque calibration, actual
d/q commands, friction and raw torque data are unknown.

Choose 16 source current display apertures .65–3.97A (current x frames
.5–1.5, 1.5–3, 3–4A; distinct y frames). Trace line/markers may be
overplotted; marker centers at different currents are not synchronized
samples. For each predeclared x ±3px, remove legend and plot borders,
color-dominance three thresholds, require >=4 columns and >=7 pixels
in each threshold. Retain 4 unresolved apertures (a1.05A black,
b2.0/2.3A red, c3.3A black); no interpolation of hidden traces.
Axis tick displacement and stroke uncertainty ±2/4 pixel, full visible ink
union, not statistical confidence, not original acquisition. The same x
window and bounds are used for matched display comparison; no export of RGB
image, source waveform or trace reconstruction.

Red vs fixed parameter center positive12/12 readable pairs; red vs Lq-only
positive13/14, small adverse display center at a1.05A. Under 2px guard
only one strict positive difference in each comparison; all 26 readable
4px-guard differences include zero. At >3A red/fixed maximum 4px-guard
upper percentage 3.179% (3.5A), not 3.2% source conclusion's exact maximum;
the source summary may refer to standstill or another aperture. No author
error or same-measurement attribution. Highest anchor 3.97A not 4A endpoint.

Reuse exact previous Fig14/15 result and frozen parameter-fit code.
For each source aperture only, evaluate each algorithm's original
MTPA operating point for nominal/identified Ld alternatives on common
identified Ld32.9mH/Lq(iq)/PM(iq) map, using OEAL native torque and
independent bilinear scalar formula; parity <=8.89e-16Nm. The existing
operating_point grid checks own-model optimum, not physical optimality.
Compare three-point common-map values (source wide current bounds and center,
not continuous proof) to narrow/wide source torque display envelopes:
10/44 and13/44 respectively at both Ld alternatives. High-current panel
c: 0/17 readable wide overlaps for both; red display4.09792Nm at 3.97A
vs static map3.85429. Preserve mismatch rather than refit or reinterpret
measurement; no full author trajectories, source data, dynamic closed-loop,
scientific or independent hardware acceptance.

```sh
PYTHONPATH=src:. python -m benchmarks.mtpa_motor2_fig16_rotation \
 --pdf /authorized/source.pdf --prior /private/prior-fig14-15.json --out /private/fresh.json
# --verify-only exact repeat, no source bytes or raw plot released.
```
