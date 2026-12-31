# Bacha reference-sensor calibration, source record holdout

Exact author dataset DOI [10.5281/zenodo.14482932](https://zenodo.org/records/14482932),
CC BY 4.0. Landing version2.0, filename PMSM-inverter-fault-diagnosis-3.0.zip:
1058798B, SHA256 88d8940ef9606fbb2aaec888e5b08596fe618600e83879fbaf7dfe8763cd6e83,
published MD5 828b25aa7fc9247614634d501956a16b.
Related article DOI 10.1016/j.dib.2025.111286, article CC BY-NC 4.0,
not independently acquired PDF. Original archive verified via existing reader,
seven calibration plus three repeated metadata/conversion member sizes/hashes pinned, no author
scripts executed or raw data exported. Not a repeat of prior17-channel
conversion audit or a fault classifier.

Nine fault acquisition records, one per fault class: leaving any one entire
record out leaves that class absent from training. No meaningful independent
same-class run holdout. Avoid synthetic time/class feature labels, rolling
history across class boundaries, random split of adjacent rows, or invented
accuracy. Instead use four distinct calibration acquisition records within
the same archive as a measurement-conversion experiment, not fault records.

Exact code/calibrage_thermistance.cpp prints setpoint, PID output, Dallas
temperature Input and analog A0 code; source declares9-bit reference
resolution. Review source text only. No evidence reference thermometer
calibration, measured physical equivalence to fault sensors or actual
timing/thermal lag is known. Distinguish sensed temperature vs setpoint.
Four logs SETPOINT30/40/SETPONT50/60 have907/641/809/710 rows, strictly
increasing nonoverlapping printed time-of-day (date/shared bench unknown);
no repeated complete line across them. temperature_data.csv byte-identical
to SETPOINT30, and thermistor_calib_data.csv exact multiset union of four
records: exclude both aliases from every split. 3067 unique rows, not
six independent records. SETPONT50 has13 rows at recorded40°C then796
at50°C; filename is not reference truth. Reference temperatures have
0.5°C increments; all ADC readings strictly0<code<1023.

Fixed author's conversion uses R=10000*ADC/(1023−ADC) followed by
Steinhart–Hart 1/T=A+B logR+C(logR)^3, coefficients as prior code.
UTF-16 sensor_specs.csv, README and original conversion source all document
10k divider. This corrects the earlier legacy note's mistaken 1k metadata
reading without changing its hash-bound evidence files. A 1k divider is
strictly a hypothetical negative using the **same** coefficients, never
a source metadata alternative or inferred actual resistor. Neither fixed model
is an independently trained holdout because author calibration provenance
is unknown; both are direct paired reference comparisons.

Independent conditional alternative trains only other three entire
record files for each of four leave-one-record-out folds. Group-equal
weights (row weight1/N per record), solve linear reciprocal-Kelvin
least squares with three scaled columns and full-rank check. No fitted
parameter from held record, no fault data, no time or label as model input.
Keep all held observations and separately report ADC in-range/outside
training range; no extrapolation claim. Diagnostic near-setpoint stratum
uses trailing five observed entries within0.5°C of their same recorded
setpoint and ADC spread≤3 codes, not true equilibrium guarantee or fixed
physical duration. It is not a training filter, predictor or deployment
criterion. Independent scalar source-order conversion checks vectorized
result for every branch. No sensor or resistor truth inference.

Frozen results (RMSE°C all held rows, SETPOINT30/40/50/60):
fixed10k20.838/18.905/21.641/19.577; hypothetical fixed1k40.559/43.246/44.984/52.690;
train-only10k8.337/0.767/4.858/16.208. Rank3 in all folds but scaled
condition≈528–1012; reference/ADC lag and shared source calibration setup
remain unknown. In-range train-only RMSE1.295/0.767/4.858/9.418, count
92/641/809/364; 815/0/0/346 outside range respectively. Near-setpoint
counts341/141/69/32; train-only RMSE2.471/0.841/2.833/7.329.
No source accuracy target, no acceptance threshold, no fitted author
coefficient claim. Group holdout exposes particularly weak60 record
despite training fit. Data-specific diagnostic is not calibration
certification or independent hardware validation; neither temperature
truth nor learner/generalization to the nine fault acquisition records
is established. No native dynamic or physical thermal plant model.

```sh
PYTHONPATH=src:. python -m benchmarks.bacha_calibration_groups /private/author.zip --output /private/fresh.json
# --verify-only validates exact existing result.
```
