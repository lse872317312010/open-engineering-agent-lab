# Ferkl 2026 three-inertia preload FRF: local negative witness

Source [DOI 10.3390/machines14121511](https://doi.org/10.3390/machines14121511),
Machines 14(12), 1511, 18 December 2026. Exact versioned publisher PDF
[version 1797607410](https://mdpi-res.com/d_attachment/machines/machines-14-01511/article_deploy/machines-14-01511.pdf?version=1797607410)
(16 pages; CC BY). The PDF text Eq.1, Eq.5, Table 3 and rendered pages 11–12
were checked; original binary bytes have not been acquired and PDF SHA is
null. Raw experiment logs are not public. Parameters transcribed as numeric
facts; the code outputs their own deterministic transcription digest.

This limited source-scoped engineering model uses a three-inertia branch
graph in motor-side coordinates. The complete branches have two independent
nonlinear spring characteristics and common damping as in Table 3. Solve
the static angular deformation at targets +P/−P, P = 257×fraction/2.
The half split corresponds to the requested **difference** of torque
and roughly 12.85 Nm first damping point in Fig.8; this assumes a
symmetric zero net external torque. No fitting to the source figure.
Local stiffness is the derivative of Eq.1, compared with finite differences;
evaluate Eq.5 at DC. Separate linear perturbation FRF matrix solve from
independent elimination of the motor variables. The native `joint_rhs`
supports two lumps only, so a 3-DOF graph adapter uses existing OEAL
`rk4` rather than substituting two masses or writing another solver.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.ferkl_preload_frf --out ferkl-result.json
```

Use NumPy plus optional SciPy (independent matrix exponential). Dense
5–400Hz sweep at 0.01Hz, two bias orientations and seven fractions.
0.1/0.3/0.7 positive Master bias: peak 42.11/51.34/53.17Hz respectively;
70% high-Q linear peak +29.84dB despite published Fig.9 curves below
0dB (visual bound only). A 1Hz probe gives +8.88dB, which demonstrates
the strong effect of frequency resolution. This is a local tangent
model, not the authors’ finite nonlinear simulation. At 70%, a 1Nm
per-motor linear steady input predicts elastic oscillations over 2000/1100
Nm, far beyond the ±89.95Nm bias; that is evidence **against** extending
the tangent FRF to the actual finite excitation.

The source normalization uses Master encoder speed reflected to table
coordinates and one-motor torque amplitude (both commands in phase).
Dividing by summed torque shifts −6.0206dB; leaving speed unreflected
shifts +19.3713dB. Actual table encoder response is a separate channel:
at the 70% Master peak the Master response is 31.05 rpm/Nm versus 1.694
rpm/Nm table response. No channel substitution.

At 53.17Hz, two native RK4 grids (100/25µs) integrate the *linear* three-
inertia graph adapter with zero initial perturbation and 1Nm/branch
sine for 2s. Exact augmented matrix exponential supplies the independent
oracle. Fit sine/cosine in the final 1s; Master amplitude ~4.011rpm/Nm,
not steady 31.05rpm/Nm. Numerical errors ~3.52e−5 and 1.37e−7 in mixed
state units demonstrate refinement; these finite-window values are
not author dwell or estimator.

The true nonlinear time response depends on finite excitation and the
5Hz torque LPF driving damping, active current/preload loops, unknown
sampling, dwell and measurement estimator. Figure 9 is itself a fit
to identification data, not an independent validation trajectory.
No claim of paper error, fit repair, controller admission, raw-log
comparison, full paper replication or hardware validation.
