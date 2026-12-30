# Zhang high-speed discrete current loop, 2020

DOI 10.3390/en13061458. Exact CC BY 4.0 publisher PDF is 17 pages,
8,311,142 bytes (SHA pin in benchmark). Exact HTML-linked Fig.13, 16, 19,
22 JPEG identities are separate. Source URL:
https://mdpi-res.com/d_attachment/energies/energies-13-01458/article_deploy/energies-13-01458.pdf?version=1584701827
and https://mdpi-res.com/energies/energies-13-01458/article_deploy/html/images/energies-13-01458-g013-550.jpg
(replace 013 with 016/019/022). Download authorized exact bytes locally
as source.pdf and fig013.jpg etc. No raw source redistribution.

The strict OEAL PDF importer rejects this PDF because Poppler output
contains embedded control glyphs on pages 1, 4 and 7:
pdftotext -enc UTF-8 source.pdf -.
Page 1: U+0001 (4), U+0002 through U+0007 (2 each), U+0008 (1);
page 4 U+0010/U+0011 (1 each); page 7 U+0010/U+0011 (3 each),
U+0012/U+0013 (4 each). Page breaks are explicit. No silent sanitization.
A visually reviewed independent math transcription is ingested with
source_kind=transcription and exact character anchors, separate PDF SHA.
The standard OEAL compiler generates the real two-axis recurrence.

Page 4 Eq8–10 and page 7 Eq25 use one whole sample delay:
word issued at k uses rotor angle k, held stationary in [k+1,k+2].
The native PMSM derivative, RK4, native Park/inverse Park and circular
average SVPWM are used, supervised by independent complex controller
and independent stationary-frame analytic integral. Eq25 assumes
exact complete cancellation of disturbance. The added constant
nominal -C/B cancels EMF in averaged discrete plant, **not author's ESO**.
Nominal gains and source Table 1 used with §4 experimental clock
5 kHz and 20/70/120/170 ms transitions. Fixed speed; no mechanical
acceleration, author inverter switching, or actual firmware.

12 cases/12,000 periods: 4 nominal, 4 estimated inductance mismatch,
2 wrong-delay/angle and 2 approximate-compensation cold starts.
3 nominal unclipped cases agree with Eq25 <2.75e-8 A. At 12000rpm,
1000*pi*L, circular limited inverter clips four commands and Eq25
deviation is 0.9775 A; retained failed ideal-cancellation condition.
At 12000rpm low gain, Lhat 0.8/1.2 gives 0.04281/0.03061 A max d
excursion; high-gain mismatch clips four commands each. Source
captions F23/24 specify low gain; prose compares with F22 high gain.
Both candidate gains shown, not selecting author hidden implementation.
Wrong lead-angle and no-delay deviations 5.7323,4.6954 A.
q-axis plain EMF and literal-real cold starts have large initial
transients; source Fig2 explicitly shows jc/jz2, so literal-real is only
a negative error stress. Author gains/ESO initialization absent.

Fig13/16/19/22 source green/magenta ink amplitude bounds use printed
16 A/div, adjacent zero lines one division, ±3 px and division ±2px
uncertainty; 20 ms/div, about 0.39 ms/px. This is rendered ink, not
raw current/precise time samples. Native nominal q negative peak
12.124/14.909 A vs source ink bounds (see result), low gains outside
and high gains inside. Noise/ripple/rendering and missing source
conditions remain; this is not an original waveform reproduction.
1.0 ms low-gain 0.3 A/5ms-dwell target vs source unspecific “reach”
criterion, no source bandwidth inference or false match.

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPYCACHEPREFIX=/tmp/zhang-empty \
PYTHONPATH=src:. python -m benchmarks.frontier_zhang_flywheel \
 --source-root /authorized/source-files --out /existing-parent/new-output
# same command --verify-only; exact-byte trace/models/result/receipt
OEAL_ZHANG_FLYWHEEL_SOURCE=/authorized/source-files PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_frontier_zhang_flywheel.py
```

Pillow and Poppler for the scoped source readback. Source full loop,
ESO, hardware and scientific acceptance remain false.

Source-bound StudyTools/B1 integration preflight: [exact receipt-based rejection
and minimal profile proposal](zhang_study_preflight.md). This does not create
a registered B1 experiment or claim its score.

The [protected scheduled-current archive replay profile](zhang_study_replay.md)
checks three exact source-bound protocols and separate interval metrics without
claiming B1 acceptance or another solver.

For a new bounded actual native run, use [the one-case source-bound
execution adapter](zhang_study_execute.md), which reuses the existing
solver and verifies exact output bytes with another execution.

The [two-paper checkout-local study contract](paper_study.md) routes only explicit reviewed Zhang and LC identities. It preserves the source/clock/receipt and avoids a generic command runner.
