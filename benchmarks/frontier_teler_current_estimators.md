# Teler VCS/LUTE/ELUTE: source-bound conditional estimator diagnostic

Krystian Teler, Power Electronics and Drives 2026;11(1):23–40,
DOI 10.2478/pead-2026-0002. Official CC BY4 publisher VOR PDF, 18 pages,
13,743,813 bytes, exact local SHA pinned. No PDF/figure/raw data redistribution.
Source experiment Lenze MCS14H15 2.5 kW, 1500 rpm, 6.6 A, id*=0, 25 distinct
speed/load points 10,25,50,75,100% speed; 0,25,50,75,100% torque. Source
PSO VCS R=1.38 Ω, Ld=Lq=39.7 mH, psi=.3484 Wb; inverter commissioning
R=1.32 Ω, Cout=1.47 nF, dead time 3.91 µs. The actual pole count, sample
period, original flux LUTs, complete timing, raw logs and controller gains
were not recovered from text. Do not infer from rated values or vendor name.

## Actual displayed author data, separately from our model

PDF page14 Fig10/11 original embedded rasters xrefs197/198 have 1970×490
pixels; inspect pinned decoded RGB hashes. Classify exact solid colors by
column support inside five manually read axis boxes, left-to-right speeds.
All150 bars are read. Top solid color is inset from the antialias outline;
center correction 2px and top aperture [-5,+1]px, frame ±1px (deliberately
conservative). These are display extraction intervals not experimental error
bars. Mean/median/min/max/range computed across 25 bars in each group;
sample std interval via centered projection triangle inequality, also retain
population std interval, source std convention not asserted. All36 reported
Table1 summary values compatible within aperture plus printed rounding.
Source CSCL LUTE rated speed/load adverse bar ~3.6667A center, interval
3.5827–3.7518 covers printed 3.668. Table1 group means support general trend,
not universal dominance at all points. Eq17 verified visually uses vector
RMSE sqrt(mean(d_error²+q_error²)), not mean of per-axis RMSE. No source raw
record recovery, no re-estimation of actual original LUT or PSO fit.

## Independent synthetic native conditions

Source Eq5 is modified sequential Euler: updated d current in q update.
Eq8/11 use previous current increments for cross-derivative terms, with
new d/old q (and old position) for f_d in q back-EMF. ELUTE Eq11 theta
derivative uses mechanical speed, not electrical speed. Separate generated
primitive anchor, direct handwritten recurrence, independent current-map
Jacobian solve, and independent flux-coordinate model. Source parameters R,
L, psi treated as conditional linear model only. Wave uses p=4, periods
100/500µs, prescribed speed oscillation ±15% at 10Hz around 150/1500rpm;
these are assumptions. Synthetic magnetic map constructed from reciprocal
coenergy term gamma*d²*q², cross coefficient .007H; nonlinear gamma
-.000015 and angle terms .0015Wb sin(6θ), .001Wb cos(6θ), not measured LUT.
Guard differential matrix positive eigenvalues >.001H. No original FEA or LUT
claim. Native OEAL linear PMSM current derivative and RK4 helper integrate
held dq voltage at each step. Synthetic nonlinear derivative uses injected
source-scoped map; independent flux-state differential uses Newton inverse
and 8 substeps vs native current-space 4 substeps. Fixed prescribed speed,
no mechanical dynamics or original current feedback switching. Eight true
traces ×500 transitions; 56 repeated estimator cases (starts via known
true current at index6 to furnish historical window). Truncation and current
domain guard retained; RMSE is completed prefix if rejected, not comparable
to complete-case runs. The speed RMS includes attempted final sample count.
Explicit Jacobian Euler can fail at high speed/500µs even though differential
matrix is positive: this is discretization/step-size counterexample, not
proof Jacobian model is unstable or author issue.

Source Eq13 SG center derivative of seven position points, latest observed
sample k corresponds to center k-3 (update k→k+1), not current sample.
Independent polynomial endpoint fit and noise-gain compare; the selected
window has exact quadratic derivative and center delay 3Ts. Wrong use of
wrapped angle without unwrapping can cause huge speed impulse/guard
rejection. Source author exact resolver timing not bound. Open-loop
estimators run on independent synthetic plant, not original CSCL/SCL;
source data, LUT, sensor and hardware remain unconfirmed.

CLI `PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.frontier_teler_current_estimators /absolute/source.pdf`.
Actual plot audit requires optional PyMuPDF (hash checked before import).
Minimal tests cover source identity, generated primitives, SG and small
native reference; full optional source tests skip when decoder unavailable.
No original experimental acceptance or full hardware claim.
