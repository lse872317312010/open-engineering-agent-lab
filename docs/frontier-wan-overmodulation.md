# Wan vector dynamic overmodulation, source-scoped offline evidence

- DOI: [10.3390/electronics15245954](https://doi.org/10.3390/electronics15245954).
- Publisher [HTML](https://www.mdpi.com/2079-9292/15/24/5954) and official online PDF,
  20 pages, were inspected. The code stores a typed numerical/source anchor transcription and
  its hash, **not** a source PDF or its hash.
- Table 1 has a blank pole-pair value. No estimate from the plotted torque or speed is admitted.
  The fixed-speed electrical projection uses a coordinate proxy of one pole pair with signed
  electrical speed ±600 rad/s. Initial currents are [-5, 8] A, reference [-6, 15] A; all angles
  and these currents are synthetic, not the authors' trajectory.

## Reproduce

From the OEAL checkout (NumPy base dependency only):

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.frontier_wan_overmodulation \
  --output-dir outputs/wan
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.frontier_wan_overmodulation \
  --output-dir outputs/wan --verify-only
```

Create the parent of the output directory beforehand. The run writes four fixed files atomically:
source-transcription.txt, trace.csv, summary.json, receipt.json. Verify-only recomputes the fixed
fixture, validates exact bytes and file set without writing. The receipt binds the known native
source module bytes and actual import paths, run script, source transcription, Python and NumPy
versions and artifact hashes. Exact-byte verification is for the same trusted runtime, source
checkout and caches, not hostile-host or cross-version attestation. Rerun the numeric tests
if changing supported runtime; do not substitute a resealed summary.

The 480 pairs each use two stationary voltage holds at 50 us, eight existing native RK4
substeps per hold. All voltages use hexagon projection plus native Park/Clarke transforms and
common-mode abc duty reconstruction. Existing average_svpwm is circular-limited and is only
a negative comparator here: using it as the OVM actuator would incorrectly lose hexagonal
voltage. The reference independently computes the 5x5 augmented matrix exponential using a
64-term convergent Taylor series (no SciPy dependency). The fixture retains the prior verified
geometry/current-slope operating grid; the new matrix-exponential implementation can differ
from the historical SciPy replay in the final floating residual field, so prior byte hashes
are historical, not claimed for this runner.

## Explicit source/acceptance boundaries

- Eq16 holds only when both projections lie in the same relative edge interior.
- Eq18 prints d-axis energy derivative although the right side and definition concern q-axis.
  The corrected q-energy identity is verified separately; literal d-label mismatch is retained.
- Eq20 printed condition xi_d>0 is inconsistent with its upper-bound denominator -xi_d.
  Under Eq19, B0+gamma*xi_d>=0 with gamma>=0: xi_d<0 yields upper bound when B0>=0,
  xi_d>0 yields lower bound max(0,-B0/xi_d), xi_d=0 requires B0>=0.
- Eq37–41 raw dwell in the first sector and Eq42's literal guard are separately checked.
  Across sampled M=.91–1.0, the same-edge baseline cases give 130 valid raw dwell outcomes.
  Deliberate stress at M=1.1 and 1.25 gives 103 negative raw dwell cases not covered by the
  printed unshifted |d1-d2|>1 guard. The cubic fit calibration domain is not established;
  these extrapolations are diagnostic counterexamples, not proof of a defect in author code.
  Projecting to the original edge vertex is not equivalent to full polygon projection for
  all extrapolated cases. Common-mode abc duty columns in the trace are not source dwell labels.
- No complete author controller, MTPA, original switching scheduler, or original numerical
  comparison is claimed. Not a closed-loop study, scientific acceptance or hardware validation.
  All failures/caveats remain explicit in the summary and receipt.
