# Jiang Fig. 7 signed forecast display versus conditional steady hold

DOI 10.3390/machines13110995. Exact 18-page CC BY 4.0 VOR PDF,
3,610,949 B, SHA-256 f3f8499d421e60ae8ebb7c73209b4795d7ba86ea5432ded1ae4a85111aff789a.
The prior Jiang source-ink experiment checked Fig13/15, while ab7 used
long fixed-speed signed forecast windows at 10/2/1 kHz. This separate
experiment reads previously unchecked Fig7 vector display and reuses
the existing affine hold/comparator, with no repeat long trajectory.

Fig7 is a graph of prediction error. Eq13 explicitly previous prediction
minus current, averaged over one second in steady state. Source plotted
conventional d/q mostly positive; unknown whether source plotting
actually uses that signed convention, a reversed sign, absolute error,
or another reduction. Do not infer source data or author error.
Six selected carrier ratios 10/15/20/40/60/80. Four exact stroke colors,
axis geometry and source identity checked. PDF line aperture ±0.94 pt
includes half stroke and residual calibration allowance, not statistical
confidence. Only overlapping visible line segments support intervals;
dashed gaps at CR10 and 80 are unknown, not interpolated.

Conditional 370 rpm, p22 and h=1/(CR*f_e), nominal Table1 R/Ld/Lq/flux,
q-axis references 0/12.5/13.3 A (latter two from different Fig11 tests,
NOT Fig7 references). Source 400V and17A rating conventions remain
unknown. Test **if** ideal linear circle bus400V and 17A peak monitoring.
54 uncapped equilibrium calculations for standard, corrected frozen
Euler, and separate flux-linkage candidate, four not admitted under
conditional circle/peak constraints. All poles below unity in these
uncapped matrices, not a stability claim about the source full system.
50 accepted native single held-voltage integrations ×128 RK4 substeps
against prior independent affine flow. No full 1s closed-loop replay;
constant equilibrium cannot identify sampling epoch.

Results: max native endpoint error 8.36e-11 A; all equilibrium residuals
<6e-15 A. CR15 source conventional d interval [3.096,4.299] A and q
[.314,.741] A; conditional q12.5 A signed conventional −3.265/−1.617 A,
sign-reversal overlaps d only. Signed improved frozen −.983/.305 A
does not overlap source intervals; independent flux-linkage candidate
−.136/.026 A overlaps d only. CR20/40/60 conditional flux d/q both
overlap but does not prove same source plant or algorithm. Of readable
admitted comparisons conventional signed 6/28, reversed 22/28,
absolute 22/28; corrected 12/24,14/24,12/24; candidate flux
22/24,22/24,20/24. These counts mix independent conditional reference
hypotheses, not source trial rates. No source/HW acceptance, raw shape
publication, source script execution or full DPCC controller claim.

```sh
PYTHONPATH=src:. python -m benchmarks.jiang_fig7_source --pdf /authorized/source.pdf
OEAL_JIANG_FIG7_PDF=/authorized/source.pdf PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_jiang_fig7_source.py -v
```
CLI emits only aggregate JSON to stdout; operator chooses trusted local
output. PyMuPDF optional for exact vector source, no rasterization.

The voltage_required_V field denotes the conditional minimum DC bus
voltage (sqrt(3) times dq voltage magnitude under a circular SVPWM
limit), not terminal voltage. The 17 A peak monitor is conditional;
the source rating convention is unknown.
