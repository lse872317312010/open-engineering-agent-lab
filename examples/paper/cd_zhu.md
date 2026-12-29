# Representative experiment for a review, not a controller attributed to Zhu

Zhu, Liang and Liu, IEEE Access 9 (2021), 59059–59084,
https://doi.org/10.1109/ACCESS.2021.3072959
Published copy https://eprints.whiterose.ac.uk/173931/1/09402773.pdf
Independent transcription of §III and Appendix A p.59077. References [75–76]
are current-injection examples in that review. No implementation of those
separate papers is attributed here.

Review §III. At steady state u_d=Ri_d−ω Lq i_q and u_q=Ri_q+ω Ld i_d+ω ψ.
Rank depends on stacked operating conditions. §III.C Eq14 distinguishes the
reference and terminal voltages. A deliberately simplified test adds a radial
drop V i/|i| to the requested voltage. It is independent of Eqs15–16 and
is not a switching dead-time model. At fixed amplitude I this adds V/I to
the resistance column exactly. A second amplitude breaks that equivalence.
A.2 residual. Use a scalar voltage observation and dimensionless x, y, w after
scaling columns by the stated parameter scales and both sides by 1 V.
A.4 projection. q=P x. Denominator λ+xᵀq. K=q/denominator.
A.3 estimate. w_next=w+K(y−xᵀw).
A.5 right. The published line places the old covariance on the left of
the factor, so P_next=P(I−K xᵀ)/λ. Preserve it through a symmetry counterexample.
A.5 alternative. The independent least-squares inverse update is
P_next=(I−K xᵀ)P/λ. Verify against prior-augmented QR at every step.
The two orders need not coincide after nonparallel, nonorthogonal rows.
λ=1. P0=10000 I, w0=0. d then q. Each row is an observation index only.
Unit scales [0.1 Ω, 1 mH, 1 mH, 10 mWb, 1 V]. A separate unregularized QR
fit supplies the reported holdout feedforward voltage. No test-fitted gain.
