# He fixed24: parameter sweep source table and conditional native dq sensitivity

Exact publisher PDF Sensors 2026 DOI [10.3390/s26031072](https://doi.org/10.3390/s26031072),
23 pages, 3,526,564 bytes, SHA256
f0116f04b08066bb0f9ff0f844ec847cb3f33cb7b68a8c79c46ee2d2f843591e.
Independent new gate, not prior Fig11–14 activation, Eq5/FFRLS confirmation or
author current trajectory replay. Tables1–6 values extracted from the verified
PDF; pp15/17 visually checked. No raw source or experimental data redistributed.

Table1 nominal R=.64 ohm, Ld=Lq=5.50 mH, flux=.142 Wb, pole pairs=4. Using
native OEAL algebra and independent Decimal, recompute 54 signed errors
across Table4 speed (500–3000 rpm, 3 Nm, 0.5 A injection), Table5 load (0–5 Nm,
1500 rpm), and Table6 injection amplitude (.5–3 A, 1500 rpm, 10 Hz).
52/54 compatible with displayed estimate and percentage nearest-last-digit
intervals, whether treating nominal as exact or itself rounded. Two
Table4 flux rows at 2500/3000 rpm show printed +4.08/+4.71%, despite values
.1362/.1353 Wb below nominal .142, so signed centers −4.0845/−4.7183%.
Even rounded nominal intervals remain negative. Apparent sign convention,
printing/formatting or data-conditioning ambiguity; no inference of author
implementation error. The source's below-5% claim uses displayed nominal
central values and is consistent in magnitude, not proof of a worst-case bound.

Tables2/3, two 4 Nm tests (2000/500 rpm): proposed ZOH+comp has strictly
smallest absolute reported error for all six parameter/condition rows.
At 2000 rpm, flux errors −2.46%, −2.96%, −11.20%; only two of three
methods have abs(error)<3%, so the prose description of generally <3%
must not be generalized to the Euler-comp comparison. No exact experiment
replay implied by this source table comparison.

The sweep rows are different tests. At 1500 rpm, 3 Nm (Table4 .5-A injection),
Table5 same speed/load has different reported estimates; the supplied table
does not establish same injection or other test conditions, so do not pool
these values. No inference of inconsistency.

Independent conditional native dq check: apply each of 18 reported parameter
triples in an isotropic PMSM, three externally selected (id,iq,did,diq) points
per row, at stated speed (1500 rpm for load/injection rows). Use nominal model
voltage at the same prescribed state, compare candidate native current
derivative against independent voltage-difference algebra; 54 evaluations,
maximum discrepancy 2.62e-12 A/s. Inertia arbitrarily 1 and mechanical
derivative not used. This is a sensitivity illustration only; no author
voltage waveform, saturation, FFRLS, signal clocks or current operating points
are supplied. Candidate minus nominal voltage is derived, not measured.
Max absolute q-axis difference across chosen cases about 8.798 V; this does not
establish an actual experimental control error or inverter requirement.

```bash
PYTHONPATH=src:. python -m benchmarks.he_source_sweep --pdf "$PDF" --out "$RESULT"
PYTHONPATH=src:. python -m benchmarks.he_source_sweep --pdf "$PDF" --out "$RESULT" --verify-only
```
Requires pdftotext for source extraction; no SciPy. Full paper and hardware
acceptance false.
