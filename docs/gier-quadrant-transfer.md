# Gierczyński measured q-reflection heldout transfer (fixed24)

Exact original DOI [10.3390/en17236096](https://www.mdpi.com/1996-1073/17/23/6096),
CC BY4 PDF SHA4b31229e5f03aeffc8551ce7b7360a96d178d5d27f0b487a94e32a8aed7e2763;
official measurement ZIP SHA5eb81626c8d7eb80063eaa0421496d849a9c4ad49902457a7e28d9686c5c9649.
Companion FEM DOI10.3390/en17194796 supplement SHA
d1d1df8c2da700e2536567fbd2ea1d05bb8bba72e7dead7308c66ad37589b35a,
S5 workbook SHA cced6502d091bf78ba86174d52239891008760cd7d9ebd1632a96f3a7c0ac588.
No source files or raw rows published.

Distinct from prior 444 odd/odd same-quadrant interpolation and FEM
differential/circulation/conditional native dynamic gates. Match source
quadrant1→4 and2→3 at the same nominal 10A d index and opposite q index,
independently verify grid uniqueness and disk membership. 495
nonzero-q pairs per transfer, exclude 26 q=0 rows per quadrant.
The ideal-machine q reflection hypothesis psi_d(id,-iq)=psi_d(id,iq),
psi_q(id,-iq)=-psi_q(id,iq) is a conditional reduced-map test, not an
author procedure. Predict flux using only training quadrant voltage,
speed and equivalent resistance; apply Eq4 at actual target current.
Target own measured voltage/speed/R enter **only** evaluation as Eq7
source-derived flux, not direct measured flux truth. Actual independent
corrected torque from target workbook is separate. Retain wrong-q-parity
and training-side no-R negatives, target own-Eq7 reference and full
companion FEM lookup at actual target currents. Compile unchanged OEAL Eq7
and same anchored Eq4 as stateless torque operator, independent scalar
reference and independently weighted FEM bilinear interpolation. Nominal
FEM parity is separate from measured source comparison.

Q1→4/Q2→3 reflected flux RMS d .002694/.003277 Wb, q .002412/.003318
Wb, actual torque RMS1.836/4.060 Nm; max4.455/14.806. Target own-Eq7 torque
RMS1.430/1.643; full FEM torque RMS.789/2.159, despite larger derived-flux
mismatches d .01160/.01200 Wb and q .01239/.01260 Wb. A smaller difference
to source-derived flux does not guarantee better independently measured
torque. Wrong parity torque RMS168.756/219.170Nm; training no-R70.429/68.333Nm.
Companion nominal FEM q-parity torque RMS .03250/.01948Nm, not zero.

Electrical speed difference RMS2.131/4.310 rad/s, equivalent R difference
RMS .000834/.000738Ω; maximum d current mismatch .01561/.03445A and
q-reflected .01442/.02852A. Five target nominal AND actual points in each transfer
outside 250A disk (actual radii up to250.80A; FEM grid ±280A covers them).
Report separate 490-pair within-both-disk torque statistics; no clipping
or permission for hardware operation. Source paper discusses asymmetry
but speed, resistance, loss correction, alignment and measurement
uncertainty confound this difference. No causal inference, physical
symmetry certification, raw transient, hardware or full scientific
admission.

```sh
PYTHONPATH=src:. python -m benchmarks.gier_quadrant_transfer \
 --source-pdf "$OEAL_GIER_PDF" --experiment "$OEAL_GIER_EXPERIMENT" \
 --fem "$OEAL_GIER_FEM" --out result.json
# Repeat with --verify-only for exact aggregate replay.
```
