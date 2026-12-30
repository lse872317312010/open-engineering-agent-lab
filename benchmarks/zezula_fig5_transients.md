# Zezula 2025 existing-paper source Fig.5 transient display diagnostic

Existing article DOI 10.1109/TIE.2025.3591680 (not a new paper).
Exact public author arXiv v1 preprint https://arxiv.org/pdf/2504.12193v1,
10 pages, CC BY 4.0, 4,640,883 bytes, SHA-256
aee15df57bd89194a9f059779935f9590cd31694be9d6ba99fbbae35e29e3ee3.
Journal VOR bytes not bound here. Distinct from prior exact steady-state
MAT author dataset replay. Fig.5 on PDF page 8, middle and right columns
only; no source raw or plot data distributed.

Official author Zenodo public archive 10.5281/zenodo.15233529,
144,624,617 bytes and official MD5 a6bda045a0f5183017c0585a564d9798.
Prior exact official ZIP central directory identifies
Data_diverse_OC/velocity_transient.mat, local ZIP range
123075628–144103798, uncompressed 24,480,139 bytes, CRC32 3d9bd083.
A single ordinary Range request to the official file URL returned
HTTP 429 at 2026-12-30 17:18:45 UTC, no Retry-After and no raw bytes.
No alternate endpoint or circumvention; this is a temporary data
access blocker, not missing-license claim. The display audit does NOT
stand in for an actual data-member replay. No retry performed.
The source previously supplied raw steady-state data belongs to another
condition and is not substituted.

Original Fig.5 conditions: 10/25 turns, RFIU=1.74 mΩ, Rsc=16.14 mΩ.
Load transient 1→3 Nm at 50 Nm/s, 1400 electrical rad/s; velocity
transient 1200→1600 electrical rad/s at 10000 rad/s², 2 Nm load.
Reported reference timing t_f is fault event, not a recovered absolute
time or actual speed/command clock. Measured id/iq and fault current
are author plotted traces; plotted Te is author's processed result
from filtered signals, not unfiltered torque sensor reference.
Actual speed/issued-voltage arrays, measurement epochs and controller
state unavailable in this diagnostic.

## Independent display residual comparison

Pinned PyMuPDF 1.26.6 decodes 483 drawing objects on exact source page.
Select 25 colored source path groups (blue measured, green forward
Euler, red derived DTM) in the eight transient panels. Use actual vector
axis tick centers and visually verified numeric tick labels for each
port. No interpolation across unobserved gaps: retain positive-width
path segments; vertical transitions have zero measure. Source measured
and Euler traces are mostly stair-stepped, derived mostly linear; these
are display semantics, not proof of raw sample/hold or 100 µs
acquisition alignment. Evaluate only the intersection of measured and
both model path support. In load q-axis Euler, two positive-width
segments absent near high end: common coverage about 99% for post
window; exclude those gaps equally for both models. All other full
windows have essentially complete vector support. Do not infer reason
for omitted display segments.

For each panel, integrate exact squared linear residual between
source display centrelines on shared x-coordinate intervals; compare
independent two-node Gauss-Legendre on each interval (max RMS difference
1.55e−17 in respective units). Windows [-20,0], [0,20] ms relative to
display t_f and narrower [-19,-1],[1,19] ms to retain boundary
sensitivity. Primary ±1.25 and wider ±2 PDF points per trace bound
stroke/coordinate interpretations (actual stroke widths ~1.86–1.99
points); tick span ±.5 point. Triangle inequality RMS bound
[max(0,RMSpx−2ε),RMSpx+2ε] converted with worst tick-scale endpoints.
These are engineering display-coordinate sensitivity bounds, not
statistical or physical measurement uncertainty. Native source stroke
geometry exact within decoder; hidden averaging/filtering, calibration,
actual event timing and clipping are unbound. Overlapping intervals
are inconclusive, not a model pass/fail. Over 32 (overlapping, not
independent) pre/post/nested comparisons, derived interval strictly
lower in 16 primary and 14 wider comparisons.

Key post-fault displays:

| Condition / port | Euler RMS | derived RMS | wider bound separates? |
|---|---:|---:|---|
| load id / A | .378004 | .070932 | yes |
| load iq / A | .454219 | .085179 | no |
| load if / A | 1.597374 | 1.421403 | no |
| load processed Te / Nm | .249967 | .048840 | no |
| velocity id / A | .342791 | .062841 | yes |
| velocity iq / A | .539269 | .125190 | yes |
| velocity if / A | 1.544726 | 1.379371 | no |
| velocity processed Te / Nm | .323441 | .096051 | yes |

Full and nested pre/post windows preserved; pre-fault if display
residuals of both model traces equal under the common path integration
in both tests. At velocity transient, derived processed torque error is
larger than load transient (and derived iq post is larger), compatible
with source author's stated higher errors under varying velocity.
But from display alone no causal attribution to ATO/angle tracking,
current/voltage epoch, load or fault physics, and source plots have
different axes. No independently measured hardware trace, native
simulation or source numerical/hardware admission is claimed.
The source data blocker remains.

```sh
python -m benchmarks.zezula_fig5_transients \
  --pdf /authorized/author-preprint.pdf --output /local/fresh-result.json
OEAL_ZEZULA_FIG5_PDF=/authorized/author-preprint.pdf \
  python -m unittest tests.test_zezula_fig5_transients
```

Optional PyMuPDF needed for source vector diagnostic; exact PDF hash
and unit/integral/output tests remain available without decoder. Fresh
file only, exclusive staging and no-replace atomic link, parent identity
guard, no hostile-host or power-loss attestation.
