# ST-MFCC Fig5 and two-hold adaptation source gate

Existing DOI [10.3390/electronics14224542](https://doi.org/10.3390/electronics14224542),
Wang and Chen, publisher VOR 20 November 2025, CC BY 4.0, 13 pages,
3,642,271 bytes SHA256 387ae6df550ee22dbb49d613c404f48ca3b5ba3ab7656eae2323386b3bc6a345.
Exact original Fig5 adjacent embedded assets xref318/319, not a reconstructed
figure, are pinned in code. No source image/raw data published. Generic
strict PDF intake correctly rejects eight original page3 control glyphs;
unaltered Poppler extraction SHA ac4d6e0e6c5459ed3c1549de70df8faf941d5d31a74c4475acbead1cdf5b704b,
36,436 bytes. This specialized exact-source diagnostic does not alter
the importer or claim successful generic intake.

Source Table2: R=1.6Ω, L=9mH, flux=.006 Wb, p4 and 10kHz sampling,
control, PWM. Source §4.3 d-axis injection amplitude .1 A, Fig5 initial
alpha_c=30, but actual k1,k2,k_alpha, bus, controller state update/accumulator
and data acquisition implementation not specified. Existing locked
frontier_delay_audit historical 30 trajectories/6000 control periods and
Eq14/15/16 negative cases retained, not replayed.

Fig5: nine original black-reference ink variants (three thresholds and
three apertures) each show 145 distinct visible positive pulse groups.
The printed 0–1.5 ms axis and 100 µs control timing permit only 15 intervals,
whereas if each distinct peak corresponded to a different control epoch,
144 intervals would span at least 14.4 ms. Plot scaling, trace decimation,
aperture, or clock semantics may differ; no inference that the authors'
hardware sampling is incorrect. No waveform reconstruction. Positive
alpha ink spans five disjoint level bands even at ±4px independent
axis/ink guards: start27.67–36.34; early58.12–72.48; rising75.20–85.35;
mid96.24–102.67; late107.87–114.55; another tail105.40–112.33.
Under direct unfiltered constant k_alpha sign-output interpretation,
positive alpha can have only one nonzero magnitude, not these multiple
bands. Hidden accumulation/initialization/filter/plot semantics remain
unknown. Nominal alpha_m=111.111 and exact held-pulse gain110.129 both
fit the tail range. No adaptation rate fitted to an uncertain clock.

Table1 displays i(k+2)/r = alpha_m/alpha_c. For a positive reference,
a smaller alpha_c therefore overshoots: the opposite of the source
prose below Table1. With matched standstill ideal zero initial current
and first zero pending voltage, the second 100 µs held command
u=r/(alpha_c*T) gives exact RL gain
alpha_eff= (1−exp(−R*T/L))/(R*T)=110.12928363639 A/(V s).
Use the exact prior OEAL native fixed-speed component for two holds,
and independent analytic RL. Five alpha values (30, alpha_m/3,
alpha_eff, alpha_m, 5alpha_m) with ±0.1 A references, twenty native
holds; negative pulse is a comparator not a claimed author condition.
At initial30 positive r: requested33.333 V, Table1 Euler predicts
.370370 A, exact native .367098 A; unknown bus or clipping is not
assumed. At nominal111.111 Euler equals .1 A while native .099116 A;
at alpha_eff exact .1 A. Native endpoint error ≤7.41e-14 A.
Literal Eq16 direct output per positive unit k_alpha is ±1/0; nonpositive
divisor rejected by prior adapter, not usable as next alpha. Exact
measured-hold sign and Euler sign both retained, including different
zero crossings. A hypothetical positive accumulator moves away from
the target for positive reference; reference sign reversal reverses
that direction. The negative polarity-normalized sign is a direction
witness only, not an author controller, gain or stability proof.
Source Table3 claimed 2-cycle ST-MFCC responses at all five printed
conditions, including Lc=0.2Lm and Lc=3Lm mismatch, remains source-only.

Run the bounded native/display gate (optional PyMuPDF required for
source extraction only):
```sh
PYTHONPATH=src:. python -m benchmarks.st_mfcc_adaptation_source \
  --pdf /authorized/exact.pdf --output /private/fresh.json
```

Cloud rollback lost original code formatting. Exact prior result
6c89222b496855c97d7f7567a0e938e8048df821f12aaf2c4cbc46a6fbf484c3
was preserved; self-authored reconstructed code hash changed to
37ed6b8132f0430b473cb25f1a3d7f57f000d56b34d0d10b032a88189819910d.
The authorized twenty-hold/source replay result
3996467167741197b8e4d78fa8aec1b988cb3a8a7e1e83930d127c4bae57a228
is exactly equal in every parsed value except code_sha256. This is
not a claim of old code byte equality. No full loop, author strategy,
original raw or independent hardware acceptance.
