# Wang SSFM Fig4/Eq5 cross-speed current consistency

Existing DOI 10.20965/jrm.2026.p0928, exact JRM 2026 publisher PDF (CC BY-ND
4.0), 10 pages, 3,845,104 B SHA-256
`4d8a19aca868ee76953fba9c89d3033d4dfc63fdc5b9585ec99fd5f3b3461cf6`.
No source, derived raster, original figure, waveform, or chart data distributed.
Only aggregate independently derived numerical intervals. Prior Fig5 audited
aggregate SHA `b17b61c4fd14c1d400aac6e787d4e1986d988fcf8adaa979487325df807ed0a0`
(4497 bytes) remains separate, no rerun or replacement.

Source §3.2.1 Eq5 states under no-load constant angular velocity drive torque
=friction torque=Kt*I. Fig4 p5 shows measured filtered current at four speeds
0.1/0.3/0.5/1 rad/s; prose says around 0.25 A at 0.1 and approximately 0.3 A
at 1. The source current convention (e.g. amplitude, RMS, q axis), true
speed/motor vs output frame, Kt, inertia and filter epoch are not available.
The prior Eq2/3 numeric Table1 interpretation remains conditional: Fc=.70644
Nm, Fs=.62438 Nm, vs=.017762 printed m/s, visc=.36018 printed Nm/s, beta70.
No correction of authors' units or re-estimated controller parameters.

## Source display bounds

Original PDF page5 embedded image xref49 exact RGB decoded in memory,
1182×969, SHA256 `0877d359d983daa19899923d76bb96ff17aebbc7dfd8686ef947e10d089a3ed5`.
No new raster materialized. Four distinct source colors and separate panels;
current axis labels .300/.200 A independently read by OCR during audit and
confirmed with dark tick centers at rows 36/209, 271/444, 505/679, 740/914.
20/40 Euclidean RGB thresholds and fixed common x150–849 (about 1–14s of
labelled 0–20s display, away from legends); all 700 columns have visible color
support in each panel and threshold. The y crop extends 20 pixels beyond
both anchors to avoid clipped upper trace; edge-color support rejects rather
than imputes. Per-column median of colored y marks collapsed to equal-x
centroid; not original time-sample arithmetic mean. Independent ±1px tick
anchors and ±2px ink coordinate aperture, union of both color thresholds.
Broad visible ink envelope separately uses all supported extrema, not the
whole measurement or statistical error bound. Equal-x centers approximately
.251419/.270982/.270445/.284711 A; .3/.5 slight reversal is within overlapping
display bounds. Broad visible intervals .238150–.264740, .247977–.295376,
.237931–.297126, .266667–.307558 A. Only numeric source display properties.

## Fixed training and held model comparison

Train conditional Kt interval only at .1 rad/s: `[F_low/I_high,F_high/I_low]`.
At training positive torque/current are correlated by definition, ratio-to-self
exactly1, residual exactly0; paired corners checked. At .3/.5/1 holdout no
refitting: torque/current interval and ratio, predicted current and residual
`Kt*I−F` via independent endpoint ranges. Distinguish centroid sensitivity
and conservative broad visible ink. Two additional prior Fig5 numeric
comparators: reviewed red tail slope .1615012106537531 and intercept
.708454398708636 (OLS on plot x>=.5; values at .1/.3 explicitly extrapolated,
not source parameter or measured Fig5 value), and prior directly displayed red
intervals .1/.5/1, .3 not available and retained as unavailable. Plot labels
N and r/s do not establish Nm or rad/s; same angular torque frame conditional
only. Fig4 and Fig5 may share data, so heldout is to this model comparison,
not independent hardware experiments or authors' train/test split.

Literal Eq2/3 torque ratio F(1)/F(.1)=1.439101498, source broad current
ratio 1.007278–1.291446 excludes it under this coordinate and Eq5 hypothesis.
Calibrated broad numeric Kt2.799619–3.112198; held1 net torque residual
−.320055 to −.109438 in *conditional torque units*. Literal centroid0/3,
broad2/3 overlap held points. Prior line extrapolation centroid1/3, broad3/3;
direct red centroid1/2, broad2/2. No source error claim or proof of which
normalization or friction parameter is correct.

Existing source compiler Eq2/3/5 exactly agrees with independent scalar
reference in four cases (torque/current at unit numeric Kt). Existing native
OEAL `joint_rhs` tests the sign and magnitude of net torque port over
training-paired and held interval corners; equal numeric shaft speed, no
strain, ratio1, dummy inertia1 kg m², dummy stiffness1 solely to normalize
identity `J_dummy*acceleration=net torque`. No integration, actual plant
acceleration, load torque, Kt estimate, motor electrical trajectory or
physical hardware inferred. Previous gait, Fig10/11 and filter dynamic
claims remain unresolved; no full scientific/hardware acceptance.

```
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. python -m benchmarks.wang_ssfm_current_consistency \
 --pdf /authorized/actual.pdf --prior-fig5 /local/reviewed.json \
 --output /canonical/fresh-private.json
# Add --verify-only for exact existing canonical output replay.
OEAL_WANG_FIG4_PDF=/authorized/actual.pdf OEAL_WANG_FIG5_RESULT=/local/reviewed.json \
 OEAL_WANG_FIG4_RESULT=/local/derived.json PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_wang_ssfm_current_consistency.py
```

Optional PyMuPDF for source display only. Source bytes, prior verified aggregate
and implementation pins enforced before decode. Atomic no-follow canonical
parent descriptor protocol reused from Qu; source-local output and prior
path rejected, fresh exclusive stage/full-write fsync/hard link, cleanup on
short write or failure, bounded exact verify-only. Trusted operator-local
nonconcurrent workspace; not adversarial concurrent rename or power-loss proof.
