# Classic 4.4 Zhu/Howe source slot-and-pole factor audit

Zhu & Howe, IEEE Transactions on Energy Conversion 15(4):407–412 (2000),
DOI 10.1109/60.900501. Verified institutional copy
[White Rose record](https://eprints.whiterose.ac.uk/id/eprint/889/),
314,784 bytes, SHA-256
`0b0d96cee6828b13c12757af3fca65808f3d6fafd069be89e3a1683adfde95db`.
Same exact copy as prior Fig2, skew and pole-arc audits. This audit is distinct:
Fig3/5 and Tables I/II only. Source PDF, page images and waveform records stay
private; repository includes no source bytes.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_zhu_slot_factor \
 --pdf /absolute/source.pdf --output /absolute/result.json
PYTHONPATH=src:. OEAL_ZHU_SLOT_PDF=/absolute/source.pdf \
 python -m unittest discover -s tests -p test_classic_zhu_slot_factor.py
```

The output must be a fresh path in an existing, unlinked directory.
The runner verifies exact component transcription, spec, shared loader and
compiler implementation SHA-256 pins before source rasterization or model
execution. It stages a complete result in the destination directory and
publishes via exclusive hard link; pre-existing files/symlinks and concurrent
destinations cannot be overwritten. A source/core/serialization failure creates
no final result; staging files are cleaned. This guards ordinary local artifact
identity, not adversarial host or interpreter integrity. Hardening leaves the
reviewed aggregate bytes unchanged.

Source Eq1 uses (N_c=\mathrm{lcm}(Q_s,2p)) for fundamental mechanical spatial
order. Eq3 factor (C_T=2pQ_s/N_c=\mathrm{gcd}(Q_s,2p)) is empirical peak
goodness, not a first-principles amplitude prediction. The source explicitly
does not establish a formal amplitude relationship. All 25 printed factor
pairs in Tables I/II checked exactly, including distinct slot-and-pole
combinations with same spatial order but differing amplitude factors.

Fig3 original comparison assumes 180 electrical-degree magnet arc, full
radial magnetization, two winding families. Eight interior markers at pole
pairs 2–5: four nonoverlapping and four overlapping. The four axis-border
points at pairs 1 and 6 excluded, not interpolated. Fig5 13 two-pole brushed
motor markers Qs=3…15. These are source design displays, not hardware
measurements or raw curves. Marker center fixed by direct review on 120dpi
source raster; local visible dark ink checked. Fig3 y113–349px
8–0Nm; Fig5 y140–370px 1.5–0Nm; vertical ±4px boxes. No joint axis
calibration uncertainty or statistical confidence claim.

Calibrate only Fig3 nonoverlap pair2 (6 slots,4 poles,Ct2), coefficient
0.61017Nm per Ct. Held seven points 7/7 center and propagated box overlap
including overlapping winding; wrong direct LCM amplitude scaling only 3/7.
Separately calibrate Fig5 Qs3, Ct1, coefficient 0.60000Nm per Ct. Twelve
held odd/even slots all 12/12 center and propagated box overlap; direct
LCM amplitude scaling 1/12. Fig5 odd/even differs approximately factor-two
within the source geometry; no general claim for other designs.

21 designs ×100 spatial phase evaluations of the existing
`zhu_cogging` compiler, translating only predicted peak into one sinusoid
amplitude. Independent sinusoid product agrees to machine precision. This
is a scoped compiled harmonic proxy, not actual electromagnetic or closed-loop
motor simulation. It imposes the fundamental order and calibrated amplitude
rather than identifying all missing harmonics. No full source numerical,
original hardware, FEM or scientific acceptance.
