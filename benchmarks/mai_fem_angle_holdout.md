# Mai et al. angular FEM map holdout diagnostic

[Current Harmonics Minimization of Permanent Magnet Synchronous Machine Based on
Iterative Learning Control and Neural Networks](https://doi.org/10.3390/machines11080784),
Machines 2023 11(8)784. Author dataset
[10.5281/zenodo.7866449](https://zenodo.org/records/7866449), v1, CC BY 4.0.
Publisher exact HTML was available; direct PDF download denied, no PDF-binary claim.
Required source files supplied locally by operator: Flux_Toruqe_Maps_Matlab.mat,
GammaDefinition.pdf, ReadMeData.txt, Psi_d.csv, exact byte counts, SHA256 and
repository MD5 in the CLI. The freely reusable data are actual author FEM maps,
not physical measurements. No original data redistributed. SciPy optional
numeric MAT reader must be installed separately; no author MATLAB table objects
or code executed, no Simulink or MATLAB runtime.

```sh
cache=$(mktemp -d)
PYTHONPYCACHEPREFIX="$cache" PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. \
OPENBLAS_NUM_THREADS=1 python -m benchmarks.mai_fem_angle_holdout \
 --source-root /path/exact-author-files --out /private/new
PYTHONPYCACHEPREFIX="$cache" PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. \
OPENBLAS_NUM_THREADS=1 python -m benchmarks.mai_fem_angle_holdout \
 --source-root /path/exact-author-files --out /private/new --verify-only
rm -r "$cache"
```

Trusted checkout/interpreter and private output parent. Atomically publishes
aggregate result.json and receipt.json; verify-only regenerates and checks exact
inventory and bytes in same numerical environment. No per-row raw or fitted
map data exported. Optional exact-source unit test with OEAL_MAI_SOURCE_ROOT.

Source 37 gamma × 63 current APs = 2331, 61 rotor samples including actual
endpoint. Author removes 36 repeated zero-current APs; the additional +/-180
gamma duplicates are audited before canonical selection. Source rated max
360 A peak (Table 1); 936 unique above-rated APs rejected, 1297 in-rated APs.
GammaDefinition uses Id=-Im*sin(gamma), Iq=Im*cos(gamma). Both MAT and CSV d
flux agree exactly; CSV header time [ms] conflicts with README 2.5 seconds.
We normalize to one rotor electrical cycle independent of absolute time.
Endpoint closure discrepancy stays disclosed; no overwriting source arrays.
Use even 0,2,...58 electrical-angle samples for harmonic fit and mean, odd
1,3,...59 held out, disjoint. Linear comparator uses adjacent even knots
including actual endpoint 60 for the last held sample. Harmonic basis DC,
6,12 chosen from paper's fifth/seventh and eleventh/thirteenth phase harmonics.
This is angle holdout at same current points, not independent current-point,
FEM or hardware validation. All failures retained, no source data are altered.

For held angles at 820 rpm fixed current, derived Eq. 3/4 voltage algebra
is compiled with actual author map fitted harmonic values and derivatives,
and independently verified using native Park and inverse Park of complex
stationary-frame flux derivative. Voltage-circle comparisons are just fixed
speed synthetic operating-point diagnostics. Nominal linear OEAL PMSM torque
is contrasted with source FEM averaged torque and zero-current cogging ripple.
ModelParameters inertia placeholder is unused for static torque. Existing P7
local affine angle models hard-guard current at 2 A and fixed angular/pole
coordinates; they cannot be substituted for this full traction map, so this
is not a native angle-dependent dynamic PMSM plant or closed-loop admission.

No author ILC/NN weights, author dynamic traces, current inversion or new
hardware test. No reproduction of paper Table A1, no scientific acceptance.

## Follow-up energy admission gate

Run the independent [rated-domain coenergy and torque admission
diagnostic](mai_energy_admission.md) using the same exact sources. It
tests current-plane circulation, Jacobian asymmetry, angular torque
derivative and fixed-current work balance. It retains numerical quadrature
uncertainty and unresolved seam/gauge residuals instead of claiming
nonconservation or admitting a native angle-dependent plant.
