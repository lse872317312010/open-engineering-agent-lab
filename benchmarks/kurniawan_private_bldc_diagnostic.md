# Private Kurniawan BLDC source-data diagnostic

Kurniawan, Faridah, Sunarno, HardwareX 26 e00799 (2026),
DOI [10.1016/j.ohx.2026.e00799](https://doi.org/10.1016/j.ohx.2026.e00799).
Author archive DOI [10.5281/zenodo.20035899](https://doi.org/10.5281/zenodo.20035899),
author GitHub commit `e5da3e5536a11dbe173d8ce2db644902c3ccb8c1`.
Publisher pages 5, 6, 17 were available as rendered text, not verified PDF
binary. The repository hardware license does not establish separate CSV data
rights. **Run only with operator-authorized private inputs and sufficient
rights. This benchmark provides no data reuse or redistribution permission.**
Do not publish the outputs without verifying rights.

The four required exact local source paths and byte/SHA-256/Git blob pins are
in the benchmark. No raw CSV included, fetched, redistributed or executed.
No author scripts, hardware communication, or network. Output includes only
private aggregate diagnostic metrics, source hashes and compiler provenance.
No per-row data, predicted waveforms or raw data are output.

Trusted reviewed checkout, private input and output directories, fresh empty
cache prefix, and original operator-supplied local files:

```sh
cache=$(mktemp -d)
PYTHONDONTWRITEBYTECODE=1 PYTHONPYCACHEPREFIX="$cache" PYTHONPATH=src:. \
OPENBLAS_NUM_THREADS=1 python -m benchmarks.kurniawan_private_bldc_diagnostic \
 --source-root /private/authorized-local-tree --out /private/fresh-result \
 --confirm-authorized-private-use
PYTHONDONTWRITEBYTECODE=1 PYTHONPYCACHEPREFIX="$cache" PYTHONPATH=src:. \
OPENBLAS_NUM_THREADS=1 python -m benchmarks.kurniawan_private_bldc_diagnostic \
 --source-root /private/authorized-local-tree --out /private/fresh-result \
 --confirm-authorized-private-use --verify-only
rm -r "$cache"
```

The CLI verifies source and compiler identities, exact CSV shape, finite
values, cadence, labels and duplicate raw/processed bytes before numerical
evaluation. Outputs are staged and checked before publication; verify-only
rerenders and compares exact artifact bytes, rejects changes and extra files.
This assumes a trusted host and private paths; not hostile-host attestation.
Repeated bytes are expected in the same reviewed numerical environment.

Scope: source Eq. 5 mechanical balance and Eq. 6 DC-bus-current torque proxy,
conditional ZOH with J=.002, B=.001, Kt=.32, interval .1 s. All four combinations
of speed/torque shaft scaling (1 vs ratio 1.57, torque 1 vs 1/1.57) retain
measured-data failure despite native compiler parity. No motor/ESC or truly
measured motor torque port. Pole metadata discrepancy Table5 P=8 vs Table2
14 pole pairs remains unresolved. Eq. 7 load-cell calibration and Eq. 8
derived motor torque conversion are not independent hardware verification;
the raw and processed dynamic CSV files are identical. The exact 121-row
model/experiment table gives 7.370329 rpm RMSE and 10.36 rpm max absolute
difference, rather than reported 14.8 rpm. A ±1-degree offset at 40 degrees
implies about +1.45/-1.48% torque variation, not 0.015%. These are source-scope
negative diagnostics, not full paper reproduction, closed-loop validation,
a corrected author model or hardware acceptance.

Optional tests use only operator-authorized private paths if environment variable
`OEAL_KURNIAWAN_AUTHORIZED_PRIVATE_ROOT` is explicitly supplied.
