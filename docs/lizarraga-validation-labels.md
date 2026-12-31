# Lizarraga fixed-controller archived validation summary and negative-step label audit

Existing DOI 10.3390/eng7080397, official publisher article CC BY.
Exact author repository commit 8c74893a15c2c110e880d41eabd0d648bd2dcc93,
MIT source/data per prior verified README and LICENSE. Original article
§5.4 preserves timing and fixed controller; Eq57 reports
K*=[4.999010, 8.003378, 0.156947]. Figure 14 narrative reports
no divergent trajectory for evaluated amplitudes.
Official data README (blob 5ad2ddccc015caaa3dd911b681f803e2a8d00ee6)
warns exact archived realization/figure linkage needs lab records.
No exact published Figure14–19 attribution is made here.

Distinct from previous 20 divergent supplementary learning logs and
28 command/driver-policy diagnostics. No old logs rerun, controller
or plant fit, author code execution, dynamic model or stability test.
Check the 46,166-byte author validation summary CSV, not a new
time-series sweep. 201 rows correspond to 67 requested amplitudes
−1000 to +980 degrees step30, reps1–3. All gains identical and round
to Eq57; all status ok and valid1, reported settling Inf, P>=1e12.
102 negative amplitudes have divergence labels, positive 99 split
6 divergence/93 no_settling. Validity means archive acquisition/report
metadata, not acceptable control. Summary does not establish whether
a plotted figure used those records. All 201 objective and total
additions compatible with conservative Decimal display-digit intervals
(largest center differences 1e-11 and 0.0093868579 respectively).

Predeclared pair: for requested A=-100°, lexically earliest member of
each visibly distinct June13 timestamp session, 16:30:29 and 17:29:55
(source tree exact commit, Git object IDs and SHA256 in code). No
outcome-based selection. Only these two MATs acquired and parsed.
Both contain 121 logged samples at 25ms/3s and 0.5s transition,
RUN/ACK, 1336 CPR and quantization checks using existing reviewed
firmware prepare helper (not recurrence or author C/MATLAB execution).
Actual jitter, PWM/voltage/current and external angular truth unknown.
16:30:29 record carries different gains, not K* or CSV event91.
17:29:55 record gains, seven source fields and Inf settling match
eval91/rep1: Je857.600756189532, Ju14259.625, Jdu3943.15,
Jobj862.969868689532, final error2.425148°, 3/121 saturation,
overshoot100%. Integer inputs cast float before squaring (int16
would overflow); independent scalar fsum checked.

## Metric semantics, signed threshold ambiguity and real failure

Exact ObjectiveFunction.m and PenaltyFunction.m use max(y) for
overshoot and max(abs(y)) > supplied pen.y_abs_max for divergence.
At -100° the latter does not enforce positive magnitude bound.
Bound record r_final=-99.970055°, max|y|132.574844°.
With source Table7 constants 1e12 and lambda_y=50000, hypothesis
pen.y_abs_max=1.5*A=-150° gives P=1003992427123.0812, matching
archived P and total J within displayed precision.
Assuming these constants, inversion gives bound−149.99999999995535°.
Actually archived validation configuration not recovered: numerical
compatibility, not proof of how evaluator set bound, nor adjudication
of author code correctness. Separate 1.5*abs(A)=+150° hypothesis does
not trip divergence branch here; early different-gain log
max|y|156.826340° does trip that alternative. Negative bound is not
physical magnitude limit. No historical outcome repaired.

Literal max(y)-r_final gives100% overshoot on negative step because
initial zero lies above final reference; separate directional metric
gives32.614555% for bound record. Both retained. Neither source
first-hit-and-stay nor paper finite suffix settling rule finds a
2% settled suffix. Absence of magnitude-guard violation is NOT control
success. No generalization to other signed records, retiming, Figure14
identity or original numerical acceptance. Attributed raw subset
stays private.

Run:
    PYTHONPATH=src:. python -m benchmarks.lizarraga_validation_labels /absolute/private/source --output /absolute/private/new.json
    # --verify-only checks exact bytes, no author scripts or hardware

Optional SciPy for two MAT records through existing decoder; minimal
environment tests CSV and guards without MAT. Atomic new output outside
source/checkout, no raw series or external origin paths in aggregate.
