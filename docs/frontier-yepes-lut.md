# Yepes et al. original H9 reference LUT: scoped numerical constraints

**Paper:** Alejandro G. Yepes, Mohamed G. Abdel-Moneim, Wessam E. Abdel-Azim,
Óscar López, Petros Karamanakos, Ayman S. Abdel-Khalik, Shehab Ahmed and
Jesús Doval-Gandoy, *General Current-Reference Generation for Minimum Stator
Copper Loss and Torque Ripple Per Operating Point in the Full Torque-Speed
Range for Multiphase Nonsalient PMSMs With Arbitrary Back-EMF*, IEEE TIE,
DOI [10.1109/TIE.2026.3688838](https://doi.org/10.1109/TIE.2026.3688838), 2026.
[Author institutional publication list](https://agyepes.webs.uvigo.es/journalpapers.html).
[Canonical supplementary archive](https://doi.org/10.5281/zenodo.21041609), CC BY 4.0.
Zenodo record API verified exact related author package, 6,023,852-byte main ZIP
MD5 7fc6838f4d218cc7d79170725613f177; normal download timed out (0 bytes).
Actual original numerical files retrieved normally from [author GitHub,
version e0bb5cfcda9f1de821622021e883eb972970841c](https://github.com/agyepes/supplementary-files-current-ref-generation-full-torque-speed-range-multiphase-pmsms-any-back-emf/tree/e0bb5cfcda9f1de821622021e883eb972970841c/main_current_reference_method)
which declares these main files identical to the paper package. The actual ZIP
itself and original IEEE PDF bytes were not acquired. Git commit blob IDs plus
SHA-256 and sizes independently verified and pinned. Do not bundle raw data;
cite paper and author repository (CC BY4). No author MATLAB/Simulink code executed,
no video or H15 data downloaded; no original physical experiment claimed.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.frontier_yepes_lut --source-dir LOCAL_MAIN_FILES
OEAL_YEPES_SOURCE_DIR=LOCAL_MAIN_FILES PYTHONPATH=src:. python -m unittest discover -s tests -p test_frontier_yepes_lut.py
```

Directory contains exact five files `LUTs_data.mat`, `angleEMF.mat`, `backEMF.mat`,
`Offline_LUT_generation.m`, `Readme.txt` from the pinned public commit.
SHA-256, size and Git blob checked **before** optional SciPy loading.
Main H9 arrays float32, 389 torque × 786 electrical-frequency points, verified axes
±19.4 Nm and 68.8–147.3 Hz with 0.1 increments; coefficient convention real cos +
imag sin of h(θ−phase). Normalized first-phase back-EMF per mechanical rad/s,
126 double points 0..2π. Machine: six symmetric phases, p=5, R=1.4Ω,
Lvsd [12,12,11.3,11.3,9.4,9.4] mH, odd harmonics 1..9. Source code selected
first-phase positive current and opposite phase1−4 positive line voltage at 50
angles in one electrical period; source constraints 4.34 A, 290 V, 2 Nm ripple.
The odd current harmonics and opposite pair are half-wave antisymmetric on
the even grid. This is not necessarily a sample-aligned all-phase guarantee.
Source torque computed as sum of normalized EMF×current; source phase voltage
includes winding R, VSD L derivative and normalized EMF×ωe/p.

## Direct numerical check

- 217,313 feasible grid nodes from f≤f1High; 88,441 out-of-domain zero padding,
  332 valid exact-zero coefficient entries. Tref_min/max match feasible-mask
  extrema; no interior holes. All valid nodes are evaluated, not a sample subset.
- At the author's 50 angles: max sampled torque equality residual 1.655e-6 Nm,
  max ripple 2.00000431 Nm, first-phase peak 4.34001473 A, selected opposite
  line peak 290.00005915 V. **No** node exceeds those sampled specified limits
  by >0.001 in the respective units.
- Stricter all-six-phase and all-15-line-pair checks at those *same* angles:
  max 4.51733576 A and 309.86572344 V; 89,133 and 136,663 nodes exceed
  nominal limit +0.001, respectively. The grid 7.2° step does not align with
  the 60° phase displacement. 147,591 all-pair maxima exceed the selected
  opposite-pair magnitude by >0.001 V at this grid.
- **Distinct dense subset**: all source row first/last/f1Low-boundary nodes plus
  1,000 uniformly selected valid indices (duplicates removed), 2,156 total.
  At 720→1440 angles the max current 4.527806→4.528749 A, max line
  311.178735→311.185865 V, ripple 2.013274→2.013501 Nm. Dense 1440 checks
  count 971 current, 1,202 voltage, 13 ripple threshold crossings. 476 nodes'
  all-pair magnitude exceeds selected opposite pair by >0.001 V. These finite
  sample-grid diagnostics are **neither rigorous continuous maxima nor findings
  of original experimental/hardware error**.
- OEAL compiler evaluates current and analytic derivative for 648 actual
  coefficient/phase probes. Independent VSD matrix L projection compared with
  harmonic eigenvalues Lh=12 mH for h=1,5,7; 9.4 mH for h=3,9.
  Current 1.78e-15 A, derivative 3.64e-12 A/s, independent L mapping 1.18e-16 H,
  voltage discrepancy 5.69e-14 V. Parseval copper loss check vs direct sampled
  phase RMS, neutral current sum, and worst-node coordinates are retained.
  This is static reference/voltage reconstruction, **not** OEAL three-phase native
  plant or a fabricated six-phase closed-loop model.

## Interpolation boundary negative

216,139 complete-support LUT cells; 1,507 partial cells touch padding.
Naive bilinear midpoint diagnostic: 386 partial midpoints inside a linearly
interpolated min/max torque envelope still have invalid corner(s); 385 exhibit
sampled mean torque error >0.001 Nm. Worst +4.85 Nm at −19.35 Nm/92.45 Hz,
3 valid corners. Deterministic 256 complete-support midpoint controls max residual
1.095e-6 Nm. Require a complete valid interpolation support or explicit
boundary-aware policy; this diagnostic does **not** establish exactly how the
unexecuted author Simulink model clips/gates interpolation.

Actual author data-based numerical reproduction of a bounded component and
stronger conditions; no original hardware/closed-loop/paper acceptance.
