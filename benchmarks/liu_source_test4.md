# Liu CTA Test 4 native full history

Existing DOI 10.3390/en17122974; exact 18-page CC BY 4.0 publisher VOR,
3,120,671 bytes SHA256 f012e54bd0bfa442a9ab14e9d763180f1430d5ed633da275f14b12cc99b67064.
Retain all reviewed Test1 full-history and Test2–4 source-display evidence;
this adds only three previously missing full 0–19 s Test4 branches. Exact Table
2/3/7 values and existing source-transcribed code are pinned. Source
sampling 5 µs, nominal 500 Hz PI current loop, 300 V bus, source switching
10 kHz (native average SVPWM, not author switching model), zero initial
state, J ×3, flux ×1.1, B ×6 and load 3→0.5 Nm at 13 s. Source Eq14
second-order reference is interpreted as 5 s edge spacing per the previous
independent display audit (26/26 vs literal period 10/26 point overlaps).
All PI/CTA/STA values remain the reviewed prior runner's source
transcription, with Eq8 measured q current (not Fig2 command).
Unknown inverter/controller timing, back-calculation, limits and sensor
implementation are not author-proven. No 4 A current limit imposed
(previous source assumption retained); above-rating and clips disclosed.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.liu_source_test4 \
 --pdf /authorized/exact.pdf --controller modified --output /private/fresh.json
```

This uses the exact existing Track E long-history _run, native PMSM,
dq PI, averaged SVPWM, stationary-voltage integration, and existing
digest packer. A transparent serial-only metric tap calls the original
packer for each row and returns exactly its bytes, without changing
plant/controller state or command. It independently observes contiguous
full-grid indices and error values: the original full 13–19 s suffix
peak and last excursion match the unchanged runner; it additionally
calculates precise 13–15 s pre-reference-edge local metrics. Settling
means first tick after the last excursion above ±0.1° in the specified
finite window (not a permanent guarantee or a source acquisition
algorithm). The source Table7 metrics were compatible with pre-edge
display intervals, not with the full Test4 suffix.

Independent retained contiguous 5 µs sampled checks cover stationary
flux, shaft momentum, angle/velocity, native PI state, voltage and hold,
CTA law and Euler integration, modified/standard observer recurrence,
zero starting state and load epoch. These are local independent balances,
not a second independent full closed-loop integration. Original author
samples/solver/firmware and independent hardware are not supplied.
The source Table3 modified gains a4=50 fail the stated sufficient
inequality a4>2a2²=1800 and the step disturbance violates a bounded
derivative assumption. Retain the distinction between empirical
conditional simulation and finite-time proof.

The output contains aggregate-only metrics and the full-grid digest
from native execution, no raw source image or retained trace. A failed
guard raises rather than issuing a successful artifact. The serial
publication helper requires a fresh normalized private destination.

Verified modified Eq8 branch: 3,800,000 ticks, 2m54.741s observed elapsed
(not a real-time embedded implementation benchmark). Local and suffix
peak3.514428° versus source3.38°; local recovery0.468555s versus source
0.53s; full suffix2.067885s due the subsequent reference edge. Maximum
current4.496641A, 7245 above-rating ticks, no voltage limiting. Independent
retained flux/momentum residuals ≤5.39e-8 V /3.82e-8 Nm. Exact result
SHA256 b383737323b80f84d603f1a7b3cdaabfb23a5183fabfaa4cedc187f2ca1e88c0.
The source peak and settling differences remain, not source acceptance.

Verified CTA and standard branches: respectively 2m50.673s and 2m54.353s
parallel elapsed. Both run all 3,800,000 ticks. CTA peak3.977976° versus
source3.96°, local1.057780s versus1.06s, suffix2.076005s. Standard
peak3.740769° versus3.72°, local.691470s versus.69s, suffix2.074340s.
Both local settle times round to source display precision, but peaks do not.
Modified local0.468555s differs from source.53s. All three source
qualitative rankings (peak and local settling) agree. Above-rating ticks
7140/7216/7245, max current4.490640/4.495832/4.496641A; zero voltage limit
ticks in all three. This does not establish a fair physical implementation
with limits. Aggregate 11.4M native ticks, all exact result SHA256:
CTA a6719154d86f0e502795b1f5918f4a3a103facbef871d14a70340ac164461570,
standard 153426cdeea37668773bcbc4603bb084357b0a91e9a461cec8b25da1931f6583,
modified as above. Run other two controllers by replacing the CLI name;
never overwrite previous branch evidence.

Comparison with the existing exact Fig6 source-display envelopes, not
raw acquisition: at narrow ±.35 PDF-point guard all three peak values
miss. At wide ±.60 point guard CTA and standard peaks overlap, modified
does not. Local 13–15 s CTA/standard settling overlaps both guards;
modified0.468555 s is below even the wide lower bound0.470995 s.
Full-suffix 13–19 s settling overlaps both display guards for all three,
but is not the Table7 metric. The native modified ranking is favorable,
while this discrepancy remains. These are conditional display overlaps,
not a conclusion of author fault or physical overload. Above-rating
sample durations are 35.700/36.080/36.225 ms, not a measured overload.
