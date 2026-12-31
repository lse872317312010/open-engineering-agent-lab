# Zhang fixed17: conditional sampled Table3 gain discrimination

DOI 10.3390/machines13070573, official indexed article
https://www.mdpi.com/2075-1702/13/7/573 Table3, §6 and Fig6.
Correction DOI 10.3390/machines14121507, official indexed
https://www.mdpi.com/2075-1702/14/12/1507, December 18 2026.
The separate correction restores two factors of s in Eq8; it does not
resolve Table3's printed .521 for all three KP/Jm values. Current
publisher Table3 retains .521. Previously exact original and correction
PDF hashes are historical only; no local exact binaries reverified.
No source image or raw data redistribution.

Prior Track E normalized continuous native model already compares three
equation and three printed gains to Fig6 display estimates. Prior full
sampled electrical drive uses equation gains on physical Table6 rigs,
not literal normalized substitutions. Its archive original runtime
guard remains refused and is not bypassed by this diagnostic.
Here no additional continuous trajectory, electrical current loop,
rig gain scaling, source sampling-clock inference or fit.

Use same normalized Fig6 mechanics Jm=1, JL=.75, Ks=.75, zero state,
unit step, 30 s horizon. Explicitly hypothetical control sample h=.01 s
(the legacy normalized integration period) and half .005 s; old sample
period was not the author's actual control clock. Both use the existing
native OEAL joint_rhs/RK4 with fixed plant step .005 s, no damping,
no friction, no electrical saturation. Copy the reviewed sampled outer
IPF semantics from the existing drive: measure prior angle increment/h,
compute u=z-Kp*y, hold old f for the full interval, update
z+=h Ki(1-y), f+= (1-exp(-h/Td))*(u-f). First nonzero held f tick2.
No added electrical latch, no future sample, no hidden ideal drive claim.

Independently evolve common momentum and relative oscillator, including
exact average motor speed from interval angle increment. Form the
six-state sampled affine map from basis probes, excluding the arbitrary
absolute angle (rigid coordinate). Compare spectral radius and
log(radius)/h with continuous same-gain polynomial (corrected Eq8
structure), all native steps against independently evolved exact held
map, energy/work residual each native interval, sample peaks, historical
Fig6 display boxes only, and finite-horizon both-speed 5% last exit.
Null means outside band at final recorded sample, not instability.
Sampled last exit is not a continuous or infinite-horizon guarantee.
Literal .521 retains mismatch: no claim new source Fig6 verification,
actual author timing, complete source numerical or hardware acceptance.
All hypotheses are predeclared; no gain fit, signs or values altered.

Run from clean checkout, standard/minimal Python with NumPy:
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.zhang_ipf_sampled_gain
Operator may redirect stdout to a fresh local result. Never overwrite
source or old evidence.

Actual 12 cases, 54,000 control intervals / 72,000 plant substeps.
Both clocks: corrected six peaks are within old displayed peak boxes,
literal six peaks outside (1.5877–1.6412 rad/s vs corrected
1.0374–1.0820). All sampled maps stable in reduced coordinates:
literal decay rates approximately −.0844 to −.0917/s, corrected
−.4704 to −.5738/s; no unstable author claim. Corrected sampled
5% suffix 5.97–7.01s; literal four censored, two 27.94–27.97s.
Fixed integration step isolates the conditional sample-clock refinement,
not an independent solver-order refinement. Exact independent
held solution supplies numerical comparison. Absolute angle gauge
is not treated as an unstable pole.
