# Wensing classic 8.2: private Fig. 5 geometry-scale diagnostic

Source DOI 10.1109/TRO.2016.2640183, exact 14-page author proof, not official VOR.
The private authorized PDF is 4,871,537 bytes, SHA-256
`839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4`.
No redistribution license is asserted. The author proof describes Emoteq HT
catalog performance using datasheet maximum continuous torque as an
electromagnetic similarity approximation. No actual manufacturer measurement
logs, motor identities or axial lengths are available.

Run with exact unlinked operator-local PDF, no network:

```sh
PYTHONPATH=src:. python -m benchmarks.classic_wensing_geometry_fig5 --pdf /absolute/private/author-proof.pdf --out /absolute/private/result.json
PYTHONPATH=src:. python -m benchmarks.classic_wensing_geometry_fig5 --pdf /absolute/private/author-proof.pdf --verify-only /absolute/private/result.json
```

PyMuPDF reads native vector points only; no raster, original figure image,
marker coordinates, motor identities, inferred catalog table or source path are
exported. The left Fig. 5 on PDF page 7 is calibrated from four log-radius
ticks (0.5, 1, 1.5, 2 decades in mm) and seven metric ticks (-6 to 6 decades
in steps of two). Exact color, legend, mark shape and path inventory are
guarded. Each color has 49 plotted paths plus one legend mark. Exact overlapping
marks are retained in the all-path fit; exact-center deduplication is explicitly
a sensitivity, not assumed duplicate motor identity. Distinct marker centers
number 15, 17 and 48 respectively, with nine exact x-centered radius families.

All-path exponents for torque/rotor inertia, torque/motor mass and motor
constant squared: -1.584365, 0.818970, 4.128817, consistent with printed
one-decimal -1.6, 0.8 and 4.1. Exact-center dedup: -1.488786, 0.772048,
4.108647; equal radius-family means: -1.554682, 0.820345, 4.224501.
Independent black-line slopes: -1.573429, 0.802337 and 4.110657.

Hold out the largest plotted radius family (six marks), train the other eight
radius-family means (mean log metric). No holdout fit or model selection.
Mean log-error implied geometric display/prediction ratios:
1.000258, 1.072689, 0.720353. Conservative 1-point display band overlap
6/6, 6/6, **5/6**; wider 4-point band 6/6 each.
The intervals are deterministic display perturbation bounds, not confidence
intervals or physical uncertainty. The Cauchy covariance inequality and
variance bounds are conservative; wide intervals can include opposite slopes,
so their overlap is weak predictive evidence. One narrow-band miss and
motor-constant holdout discrepancy are retained.

Separate ideal algebra: normalized thin-wall mass ∝ radius × length,
inertia ∝ radius³ × length, torque ∝ radius² × length. Equations 38–41
require fixed rotor/stator thickness and density, current density, average
shear stress, wire gauge and negligible edge effects. At fixed axial length
motor constant squared scales radius³; at fixed motor mass length ∝ 1/radius,
it scales radius². Equations 42–43 further assume fixed output torque and
ideal gearbox (negligible gearbox inertia, mass and friction); required gear
ratio ∝ 1/radius, reflected inertia invariant. Doubling radius at fixed length
is a counterexample to unqualified constant reflected inertia. OEAL compiler
runs the independently derived dimensionless expressions; no physical native
plant, control loop, manufacturer or hardware validation is implied.

Reject wrong PDF hash, links, changed dependency digests, undefined/nonfinite
geometry or unresolved training-radius variance. The exact source and all
numerical outputs stay in the operator-authorized workspace. Nothing in this
audit establishes thermal similarity, catalog provenance or real gearbox
performance.
