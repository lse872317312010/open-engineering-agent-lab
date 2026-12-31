# Albu-Schäffer 8.6: indexed exact-text scalar mechanical replay

DOI: [10.1177/0278364907073776](https://doi.org/10.1177/0278364907073776),
IJRR 2007, 26(1), 23–39. Original journal PDF bytes have **not** been
acquired or hashed. Prior source review used the public educational indexed
article text; the benchmark does not fetch, bundle or execute author files.
It repeats our independent source-informed numerical witness, not the original
paper trajectory (Fig. 4 rectangular velocity on LWR III) or hardware.

Install NumPy and optional SciPy for the independent matrix-exponential
oracle. Run from the OEAL checkout into a fresh directory:

```sh
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. python -m benchmarks.classic_albu_stiffness --out outputs/albu-stiffness
```

The self-contained derived `result.json` includes 3,000 Eq. 4/8/9/12 probes,
404 Eq. 31 fixed-point probes and six Eq. 38 native 10,000-step runs.
Original independently reviewed trace signature
`eaf2b905cdf05cccd05548d1767c661f89486305e184a7a6abe61cf3e3c2ecc5`;
reference script SHA-256
`77fd97d0f7b7d178108e6155d10973b17fda14945c06ffd8c3d045f02df1e944`.
The rolling trace hash preserves the prior serialization; byte differences
across numerical environments are explicitly reported, not silently resealed.
Numerical residual checks are independent of the hash.

Assume B=3.933, J=7.45 kg m², K=21900 Nm/rad and D=9.62 Nm s/rad in
reflected rotary coordinates (ratio 1). The [indexed journal p. 31 text](https://summerschool.stiff-project.org/fileadmin/pdf/AlbOttHir2007.pdf#page=10)
explicitly lists k₂ = 21900 N/m; this witness adopts 21900 Nm/rad in
reflected rotary coordinates. The source PDF binary and independent visual
confirmation of the printed unit remain unavailable. The adopted unit is a
conditional interpretation, not a correction to the publication.
Gravity, transmission error and all friction except D are zero; electrical
fields are unused placeholders. Native `joint_rhs` and `rk4` run a continuous
ideal torque adapter, with 100 µs numerical step, not a sampled controller.

The Table 1 gain sets (12000,811,2,.01), (12000,811,0,0) and
(4000,270.3,0,0) have equal-load stiffness 3382.24 for the first and
third, versus 7752.21 Nm/rad for same motor gains. Static output compliance
is 1/K+(1+KT)/KP, so equal displayed KP is a confounded comparison.

The [indexed journal p. 37 Eq. (55) transcription](https://summerschool.stiff-project.org/fileadmin/pdf/AlbOttHir2007.pdf#page=16)
explicitly contains the multiplier Dθ, whereas independent completion of the
square in Eq. (54) yields the Schur-complement requirement containing Dθ⁻¹.
The original PDF bytes and independent visual verification of the exponent
remain unavailable; hence this is a transcription-versus-derived-form
discrepancy, not an author-error claim. Under the stated scalar reflected
rotary assumptions, the multiplier margin is −299640.29, the derived Schur
margin +5.519706, and the minimum damping-matrix eigenvalue +5.43557.
Fixed-point convergence for 0.1/0.5/0.9 K takes at most 12/39/256
iterations. At 1.1 K, 100/101 points fail (one exact fixed point); at K the
mapping is singular. Independent linear pole check shows positive pole for
1.1 K; no native rollout is admitted in that invalid domain. For admissible
fractions, ±10 Nm independent oracle and native RK4 agree within 1.03e−11
in mixed-state absolute units. Static stiffness 2190/10950/19710 Nm/rad
matches the intended targets; the 0.9 K case still has 0.00011095 rad
terminal load error after 1 s, and must not be described as settled.

This is a bounded exact-text-derived scalar numerical witness. Original
trajectory, printed-unit ambiguity, original publication parity, scientific
and hardware acceptance remain open.
