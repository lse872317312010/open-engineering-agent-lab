# Yepes existing-paper H9 continuous-angle current-only verification

DOI 10.1109/TIE.2026.3688838; author supplementary dataset DOI 10.5281/zenodo.21041609, commit e0bb5cfcda9f1de821622021e883eb972970841c, CC BY 4.0. Five original input identities checked by the existing decoder before optional SciPy, including the 5,957,452-byte LUTs_data.mat SHA a553579a71884cafa5abe6156d34c91e5c4c660041d4b8e41e9292da40e5ed19. Existing exact source checkout main37ef8197959d189ecd2e1482fe3c0ee8e5cb7800, decoder SHA7824b83054ad5de0694bf0e8758ac6488c2894ba828d1f5509de1803ad701327, previous aggregate SHA7f0a41cc0602e37a8083c4a43ca41e14bf69a715b7b925bd94fdb7d81f04866d. No new network, original files unchanged, author code not executed. VOR and hardware remain unavailable. No new catalog identity.

The odd-harmonic phase current is a deterministic trigonometric polynomial. Every phase differs by a shift; f(theta+pi)=-f(theta). Thus all-phase continuous absolute peak coincides with first-phase continuous positive peak. Complex Laurent derivative converted to a finite polynomial gives numerical stationary candidates; root selection tolerance 1e-6 from unit circle is not a completeness certificate. Independently a uniform half-cycle sampled lower bound and maximum second-derivative bound M2=sum(h^2*hypot(Re,Im)) give upper bound sample_max + M2*(pi/n)^2/8 from piecewise linear interpolation, plus explicit 2e-10 A floating allowance. In exact arithmetic the inequality is rigorous; the implementation is not outward-rounded interval arithmetic and hence conditional numerical enclosure, not formal certificate. No assumption of polynomial-root completeness enters the upper bound. A synthetic threshold equality remains undecided.

Do not generalize from the subset: 512 deterministic boundary/interior candidates provide 64 closest source-grid-to-threshold picks; combined with 128 boundary, 64 interior, prior worst coordinates and one valid zero node gives 257 distinct nodes after dedup. This deliberately enriched subset is not representative or global. Prior full 217,313-node scan and 2,156 dense subset were not rerun. Exact LUT structure still yields 217,313 valid nodes, 88,441 invalid zero pads, 332 valid zero nodes. Only valid nodes evaluated, zero pads never accepted as physical. At 4.34 A strict threshold, 160 above, 97 at/below, 0 undecided; old diagnostic 4.341 A, 155/102/0. Maximum interval width 1.991486e-6 A; all root candidates within bounds. Highest selected lower bound at 17.7000007629 Nm, 80.0999984741 Hz: [4.530864697365269,4.530865415847284] A, stationary candidate 4.530864701572127 A, max derivative residual for that node 9.86e-14 A/rad. This tests saved LUT current shape versus ideal all-angle limit, not source optimizer tolerance, applied motor current, EMF, voltage or actual hardware. No interpolation/extrapolation claims.

Runner SHA11f2fe711efdb2b9ba79eb958bd1ba022fa82987e6a4ff457339b7bd9348f293, actual JSON SHAee42d2f48c0ab714ac888a7a0f5ba401c53eb77906b9cb3d71bf0987333bc8f2 (146241 bytes). Normal focused tests 8/8 (5 benchmark + 3 actual panel), true minimal 7 pass + one explicit SciPy MAT replay skip. Tests include exact known sinusoid, odd symmetry across six phases, exact threshold undecided, invalid shape/nonfinite/out-of-domain and incorrect source decoder rejection before import. No raw data or public changes.

## Operator-local usage

Use the original canonical Yepes manifest entry unchanged. In the exact checkout, run the additional benchmark with newly selected absolute output:

```bash
PYTHONPATH=src:. python -m benchmarks.frontier_yepes_continuous \
  --source /absolute/operator-source-folder \
  --prior /absolute/prior-aggregate.json \
  --output /absolute/new-continuous-result.json
```

For the approved result, use the optional common workbench argument
`--local-yepes-continuous JSON SHA256 SOURCE_ROOT` (exact reviewed SHA listed above).
It appends the new panel to the historical Yepes panel when the latter is supplied,
verifies source bytes and the existing canonical row with no MAT decode or controller
execution, and does not change default rendering or the catalog count. The result
includes per-node derived numerical bounds; the HTML renders aggregate summaries
only. Wrong linked paths, wrong code/source/result identities and wrong canonical row
are rejected. No raw coefficients or source images are redistributed.
