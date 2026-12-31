# Tulupov MathWorks NRMSE exact source row-span diagnostic

Preprint DOI10.5281/zenodo.22767461 v1.0, author supplement DOI
10.5281/zenodo.21826940 v2.0.0, CC BY4.0 per previously verified records.
Exact preprint and archive pins checked by prior source reader. Reuse
prior frozen cross-machine aggregate (20361B SHA
9c0e3c7795a3f5c96a88c2f5d61a958543ea4a14f720d26c9ae8a22f9518d871).
Output and verify-only exclude both source tree and checkout before computation
and recheck at publication; no overwrites. No author scripts, model fitting,
coefficient update, original metrics
recomputation or new native/control application. Previous test set and
reported failure unchanged; original MathWorks data described as measured
but no independent hardware confirmation. No raw data or source export.

Preprint p13 Table5 reports Nfit716 Ntest201 RMSE1.977 Nm NRMSE0.696%.
Equation defines 100*RMSE_test/(Mmax−Mmin), but precise row membership for
normalization is not specified. Source cross_machine.py lines170–205
defines data filtering, split, train bins, and evaluation; lines208–224
do not emit NRMSE. Previously frozen full precision RMSE1.9773867927744682
implies denominator283.9033442605123–284.3115446117136Nm if NRMSE
nearest .001 percent. Conservatively using only printed RMSE1.977 ±.0005
implies283.7760229720029–284.3278217109993Nm (closed endpoints overbound
rounding ties, not asserted exact open/closed publication rule).

Read original XLSX worksheet numeric XML cells with Decimal, including
scientific notation and row identity; no Excel formulas or author
code execution, no openpyxl dependency. Reproduce source nearest-even
binning with exact Decimal arithmetic. Source quadrant Id<=0,Iq>=0 accepts
all962 raw rows; |T|>=1 removes45, retains917. Bin d maximum distance
2.49998571225439A (5A tolerance) and q max19.95549768247611A (20A tolerance),
no halfbin ties/no tolerance rejections,16/16 bins pass min10 points/min5
distinct d bins. Seed42 fixed row assignment716/201 matches prior counts;
577 train means only for a row-definition candidate, no coefficient fit.
No external source or additional records used.

Exact torque spans Nm:
- raw all / quadrant 285.29347826086956348;
- documented |torque|>=1 / tolerance / retained 283.669202898550723;
- documented train rows283.026449275362313;
- documented test rows283.5202898550724619;
- documented train grouped means282.7126811594202838.

None of those eight source-defined stages is compatible even allowing
printed RMSE rounding (original all-retained NRMSE0.697074893%, test
0.697441017%, raw0.693106202%). Keep mismatch.

Separately evaluate one explicit alternative: raw strictly positive
torque (before documented |T|>=1 cutoff), 925 rows. Minimum0.43115942028985504
Nm at original row75 and max284.69782608695652 at row945,
span284.26666666666666496Nm. With the **same frozen numerator**, result
0.6956098004600615% rounds0.696. This is numerically compatible,
not a proven source normalization or new heldout set. It retains eight
positive low-torque rows excluded from documented fit/test inputs.
Do not infer unique denominator by searching arbitrary extrema or replace
source definition. The alternative also compatible within conservative
printed numerator interval, but not every rounded RMSE within that interval
would produce0.696. No parameter changes, no original acceptance.
Source code and paper do not independently bind actual normalization
membership; direct author calculation or exact normalization row manifest
would resolve. Original static torque model has no trajectory, applied
voltage or physical current/thermal limits/plant timing suitable for a
new no-fit native dynamic experiment.

```sh
PYTHONPATH=src:. python -m benchmarks.tulupov_span_diagnostic /private/source /private/reviewed.json --output /private/fresh.json
# --verify-only validates exact existing bytes.
```
