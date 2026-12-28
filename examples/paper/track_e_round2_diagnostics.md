# Additional bounded Wang and Liu diagnostics

Independent supplementary engineering experiments, not author-intent assertions or
scientific acceptance. These do not modify either original reviewed transcription
or the OEAL evidence pins. All assumed mechanical and controller settings are
illustrative. Sources: [Wang et al.](https://doi.org/10.3390/app15105476) and
[Liu](https://doi.org/10.3390/en17122974), CC BY 4.0.

### Wang ADRC
Current public Eqs27–35 and Table1 still do not publish conversion,
observer/controller numerical gains or TD realization. New synthetic
ratio-81 native mechanical closure demonstrates that contemporaneous
encoder acceleration has direct feedthrough 1 per b0T change, using
explicit same-state torque perturbation. With hypothetical f=mu*e''+2e'
and unknown fn replaced by z3, compatible polarity gives denominator
1+mu, printed signs 1−mu. This is a different closure from the earlier
independent-fn algebraic elimination; do not conflate them. Four 0.3 s
native runs at mu .1/.5 verify implicit residual ≤1.14e−13. Initial positive
acceleration command gives +2.727 vs −3.333 rad/s² at mu=.1; printed sign
substitution at mu=1 rejects singular system. Compatible is not necessarily
better: at .5 its peak tracking error 5.136 vs printed 2.864 rad/s.
No improvement claim. Next gate: documented physical acceleration
conversion, chosen causality/clock, gains/TD input, calibrated synchronized
raw encoder data and the six-joint experimental trajectory.

### Liu continuous twisting
Exact symbolic identity using Appendix A3 and actual Table3 modified
observer settings on *feasible* xi=(s,s²,v), s>0, not arbitrary xi:
complete the square to prove strictly negative Vdot when |rho_dot|<=280
on e1!=0 (sign symmetry covers e1<0). Limiting threshold 283.882 under this
bound; at H2=300 rational witness yields positive derivative. This is
not a finite-time or sampled-controller stability proof. Eq10 itself
remains unsatisfied. Fresh native local 240-tick simulations for all 22
candidate branches yield one-sided disturbance-rate maxima
113708–143420 rad/s³ even omitting discontinuity tick; 219–225 samples
exceed 280. Local initialization is not full history, and the true load
jump violates derivative integrability assumption at the edge. The
complete previous E run is untouched; no new full history claim.
Next gate: physically bounded load slew, actual complete-history derivative
bounds outside transitions, gain/observer error proof on the sampled
implementation, reconcile Eq13 sign and independently window source
settling metric. Note the original A3 derivative bound is one-sided
away from zero; no claims of convergence across e1=0.


## Replay

With Track E installed in the native repository:

```sh
PYTHONPATH=src:. python -m unittest discover -s tests -p test_track_e_round2_diagnostics.py
PYTHONPATH=src:. python -m benchmarks.track_e.round2_diagnostics /tmp/new-path --symbolic
```

SymPy is optional: remove --symbolic to execute only NumPy-based native
diagnostics. JSON preserves the distinction, and tests skip symbolic checks
if unavailable. Raw CSVs have 11 or 25 columns and hashes. This standalone
experiment is not an admitted study, source transcribed controller, or
updated evidence ledger. No images or original author data included.
