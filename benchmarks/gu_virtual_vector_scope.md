# Gu 2026 §3.4 virtual vector search and native segmented voltage hold

DOI 10.3390/wevj17030145; exact CC BY publisher PDF, 20p, 6,282,855 bytes,
SHA-256 37628f691b3573ad58e48a4de3340b75bacc5ad7fb9cf6592867d7771203358c.
This is distinct from existing gain-only `gu_adaptive_gain` (Fig10/11).
The existing strict PDF ingestion rejection due to control glyphs is not
changed or bypassed for model acceptance. Typed page 9–15 source anchors and
exact local Poppler extraction digest retained separately; no source raw
content or graphics distributed.

Source Fig5: six active vectors plus zero (two switch words share zero),
12 two-point midpoints (six radial, six adjacent-edge) and six centroids,
25 unique physical vectors. Fig5b V010 = 1/4 V0 + 1/2 V1 + 1/4 V0;
adjacent-active V121 uses the analogous mirrored sequence. Fig5c V012 =
equal thirds, but no ordered three-voltage dwell sequence established here.
Table1 identifies sector by strict ordering of g(V1),g(V3),g(V5). Table2
uses farthest of the three sector corners to exclude one; the remaining
two base vertices, their midpoint, and centroid are the four candidates.
Seven unique cost computations (three odd, two more base, two virtual);
25 for exhaustive enumeration. Equality in Table1/2 is not defined; reject
strict ordering ambiguities, preserve argmin ties as sets.

The printed p10 expression xp(V2)=.5[xp(V1)+xp(V3)] differs from the
normal 60-degree vector geometry: V1+V3=V2, so preserving a common affine
state offset requires xp(V1)+xp(V3)-xp(V0). Derived voltage-equivalent
difference 100V at 300V DC bus. With conditional equal gain alpha=200 H^-1
and Ts40µs it is 0.8A, while affine identity parity is ~1.26e-15A. Rotating
the literal rule to all even vectors is a conditional interpretation, not
assertion of author firmware. Evaluate source seven-evaluation search
against independently enumerated physical voltage costs; equal axis gain
Euclidean metric versus conditional 2:1 anisotropic coordinate gain ratio.
588 reference instances (546 rational points in six sectors, including
duplicate shared boundary points; 36 rotated nominal voltage equilibria;
six outside). Source equilibrium voltage magnitude 73.5648V. For each
resolved set, complete miss means no chosen label is a physical argmin;
partial nonoptimal tie means one chosen label is optimal and another not.
Equal-gain geometry: 372 resolved, zero complete/partial misses; 150
sector and 60 subsector ties not resolved. Literal rotated formula:
402 resolved, 138 complete misses and 48 partially nonoptimal ties,
12/36 equilibrium complete misses. 2:1 metric: 514 resolved, 142 misses,
14/36 equilibrium. No actual source adaptation anisotropy inferred.
The source printed approximation's validity is scoped; no author-error claim.

Native: exact source Table3 R=.559Ω, Ld=Lq=4.35mH, PM=.2748Wb, p4,
300V, 25kHz=40µs; §4.3 fixed600rpm, load12Nm. Conditional initial
id=0 and iq=12/(1.5*p*PM), exact electrical angle assumed, mechanical speed
held fixed; dummy inertia not physical. No source command/observer state.
Six phase angles for each of 18 virtual labels; for each two-vector label,
compare source symmetric quarter/half/quarter to forward/reverse equal halves.
For each three-vector label, all six equal-third permutations are explicit
conditional branches (source order not inferred). Constant-average voltage
native baseline per label/phase. 108 condition tuples, 432 pattern endpoints
plus108 averaged,1260 held intervals. Existing OEAL native rotating-frame
PMSM RK4 (two subdivisions per hold) versus independent exact complex
analytic affine hold, maximum difference <2e-12 A. Segment durations sum
to the source period; reject invalid, negative, out-of-hexagon conditions.
At all72 two-vector conditions the symmetric pattern's terminal deviation
from same average voltage is smaller than both asymmetric orders, but
not exactly zero (max torque difference 1.09e-6 Nm), and actual terminal
torque change from initial can be nonzero (different average voltages).
For triple order, maximum terminal torque spread ~0.003009 Nm. Neither
endpoint difference nor fixed-speed current derivative is original torque
ripple, integrated torque-error energy, or full loop reproduction. Source
Fig4 ideal slope illustration is not treated as a general physical exact
cancellation theorem.

Separate source Fig12–14 printed current ripples and THD (seven cases) are
reported only as source display labels. No source THD/ripple reconstructed
from one-period endpoints; exact observer discretization/gain adaptation,
initial states and measurement/aperture/raw waveform not available. No
full LESO/MPC trajectory, actual switch timing, independent hardware.

Operator-local exact PDF, bounded derived JSON only. Trusted nonconcurrent
workspace; canonical separate output parent, no overwrite; complete write
check, fsync, hard-link publication and cleanup, or existing bounded
regular-file byte replay via verify-only. Not adversarial rename/power
loss handling.

```sh
PYTHONPATH=src:. python -m benchmarks.gu_virtual_vector_scope \
 --pdf /absolute/authorized/source.pdf --output /absolute/separate/new.json
# repeat with --verify-only for exact bytes
PYTHONPATH=src:.:tests OEAL_GU_VIRTUAL_PDF=/absolute/authorized/source.pdf \
 OEAL_GU_VIRTUAL_RESULT=/absolute/separate/new.json \
 python -m unittest test_gu_virtual_vector_scope
```
