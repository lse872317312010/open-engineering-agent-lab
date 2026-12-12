# First-pitch work in the sampled drive

[Work and mesh viewer](https://oeal-engineering-workbench.lse87231731.chatgpt.site/t3-speed-feedback#work) · [Historical no-load scan](https://oeal-engineering-workbench.lse87231731.chatgpt.site/cogging-audit)

This supplement follows the 42-run speed study at `2403eb1`. It preserves those records and gates unchanged. The [diagnostic and analytic fixtures](contract.json) were frozen at `ca3692a`. The inputs were already known. The P7 archive here is a byte-identical copy of the historical OEAL scan, pinned in the contract. Both studies use xFEMM.

## Run

In this directory with the same Python 3.12, NumPy 2.2.6 and SciPy 1.15.3 used by the drive kit, run

```sh
python test_angle_work.py
python compare_work.py ../evidence/replay.zip cogging-audit.tar.xz --check report.json
python compare_work.py ../evidence/replay.zip cogging-audit.tar.xz --output fresh.json
```

For standalone use, put `compare_work.py`, `contract.json`, `cogging-audit.tar.xz` and `replay.zip` together and use `python compare_work.py replay.zip cogging-audit.tar.xz --output fresh.json`.

## Check the zero-current torque first

Relative mechanical zero is a 22.5° rotor offset. Three meshes have 19,715 (drive), 42,371 and 74,093 nodes. The scan uses a 1 m native planar depth, scaled once by 0.05 for the 50 mm stack. At zero winding current we extract the weighted stress torque and sliding-gap torque from 62 solver logs. In each grid, a fourth-order centered difference in radians of the **negative** sum of domain and sliding-band energies supplies 27 interior virtual-work estimates. The 15° pitch follows from the least common multiple of 12 slots and eight poles. Check all six sectors of the 90° field table, retaining its original periodic spline.

The maximum zero-current torque RMS discrepancy across the eight checks was 0.00987 N·m (rounded), below the registered diagnostic target of 0.05 N·m. This is numerical coherence across meshes and extraction methods in the same solver. It is neither a guarantee on the energized interpolation nor a physical error bound.

## Conditional work bound

Let s be the requested direction and x nonnegative mechanical travel in radians. Initialize kinetic energy to Jω₀²/2. Integrate s(Te − Tload) dx, omitting dissipative friction. The fixed signed 0.88 A, d = 0 comparison uses Simpson integration on each cubic segment. Its negative budget is a shortfall under that assumed excitation.

For balanced phase currents bounded in magnitude by P = 0.95 A **throughout** the trajectory, the sum of the three squares is at most 2P². Amplitude-invariant Clarke and Park give |iq| ≤ |idq| ≤ 2P/√3. Relax the admissible set to the entire d range ±0.6 A of the map and this q interval. Allow the current to change instantaneously with no voltage constraint. Within each bilinear current patch the extreme torque at fixed angle is bounded by its corners. Split the angular grid at every spline knot. For each corner and each interval the four cubic Bernstein coefficients bound the entire polynomial, including any extrema between samples. Integrate the largest signed coefficient across all corners as an upper bound on available work. The scalar verdict uses the finest and coarser grids, not the decimated plot.

A negative upper budget below −1 µJ at a required angular position on **both** grids is inconsistent with nonnegative kinetic energy there. It excludes a first strictly monotone passage under the continuous map assumptions. The model can still change direction before that point. A positive upper bound is inconclusive. The simulation phase review only inspects integration endpoints. It cannot certify the continuous cap on hardware.

| Start | Initial kinetic energy | Minimum fixed-q budget | Minimum relaxed upper budget | Refined quantized trace |
|---|---:|---:|---:|---|
| Forward | 36 mJ | −48.07 mJ | −37.35 mJ | Reverses after 3.51° |
| Reverse | 81 mJ | −4.67 mJ | +5.77 mJ | Reverses after 5.58° |
| Wrap | 72.25 mJ | +71.85 mJ | +72.16 mJ | Crosses 15° at 26.97 ms |

Only the forward fixture is excluded by this test. The warm reverse case merits a tighter phase and voltage constrained analysis. The wrap fixture crosses a pitch while failing the registered speed gate, so the two questions must be scored separately. Before the first reversal or pitch crossing, cumulative electromagnetic work less load and friction agreed with the kinetic energy change within 6.2e−11 J on the recorded trajectories. Negative curves are formal energy budgets beyond a stopping point, never actual negative kinetic energy.

Next test the same controller at new initial angles within a separately registered feasible operating range and preserve the failures here. Do not infer safe current ratings, measured cogging torque, or universal stability.
