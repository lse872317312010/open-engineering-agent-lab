# Liu single-shunt moving-epoch conditional closed loop
Existing canonical DOI [10.3390/machines14080896](https://www.mdpi.com/2075-1702/14/8/896),
Shilong Liu et al., *A Cross-Cycle Dead Zone Compensation Strategy for Phase Current
Reconstruction in PMSM Drives*, Machines 14(8), 896 (2026). The exact public 21-page
CC BY version of record is source-pinned (7,377,761 B, SHA-256
595eeae9cb4e108b60e087322e7ae5fde7acfa433f02f0e730d57b3ca298f4bd).
No PDF, raw figures, author ADC samples or original implementation is included.
This supplements, not replaces, `frontier_liu_mdz`'s source geometry/zero-speed replay
and source display evidence.

Source Eq.2 and Table 2 give switch state/DC-link current and balanced KCL. Eqs.6–11
give the timing and sampling-window restriction; Eqs.12–18 give voltage mapping.
Section 3.3 and Figs.9–11 define IDCS voltage-debt and RACS second-vector
compensation and the latter's omitted sample. The previous source-reviewed
geometry and compiled recurrences are reused byte-identically. Table 3 gives
R=.425 Ω, Ld=7.8 mH, Lq=10.5 mH, flux=.12475 Wb, p=5, PWM=10 kHz,
dead time=2 μs, ADC conversion=1 μs. Section 4.2 uses xblind=.08, so first-half
active windows are at least 6.928 μs. The actual source ADC aperture, edge settling,
PWM computation delay, bus voltage, PI gains, initial conditions and raw data are
not reported; 200 V rated motor voltage is not the DC bus. Section 4.3 source
conditions are 150/1000 rpm, 1 A load current and 2 A load-current step. Source
Table 4 RMS reconstruction errors (conventional/SSPS/IDCS/RACS) are
.69873/.22409/.21316/.16701 A; Table 5 .23009/.50869/.18586/.17297 A.
These physical reported statistics are not directly comparable to the conditional
end-epoch two-axis norm RMS below. No hardware reproduction.

**Conditional experiment:** fixed mechanical speed, actual salient PMSM electrical
native RK4, ideal switches, synthetic bus 150 V and initial dq [0,1] A. Command
selected at period start with no extra computation delay; source load current
translated into a declared q-reference 1→3 A at one third of each run, not a
claim about source load-to-dq normalization. Conditional native 300 Hz PI with
decoupling and circular voltage limit, no device drop, no ADC noise. RACS no PI
update or measurement during compensation slot, subsequent conditional PI
integrates elapsed time; in source only the sampling omission is specified.
Compensation is paired in stationary αβ, not rotating dq. Twenty cases across
two speeds, plus 48 V/high-speed linear EMF reject; retain any prefix failure.

The new lifted observer is an analytical **diagnostic candidate, not an author
algorithm**. Two DC-link samples taken at first-half active-segment midpoints
have distinct epochs. For known switch schedule, known rotor angle/speed, and
known motor model, each has affine form `z_j = h_j (M_j i0 + c_j)`, where the
row h is the physical switch-state dot balanced phase-current transform. Solve
two rows for initial dq state only after both samples exist, then propagate to
period end using completed applied holds. Rank/condition checked; no future
sample used. Independent fixed-speed analytical affine reference evaluates the
augmented five-state matrix exponential (cos/sin rotor angle and constant);
never calls native RHS, RK4 or OEAL transforms. Independent phase projection,
physical dwell mean and elapsed-time checks, compiled source recurrence vs
direct scalar/vector update. Compare oracle true end current (nondeployable),
ideal lifted estimate, naive mixed-epoch KCL treated as center and transported to
end, one-period stale angle in observer, declared model mismatch
(R×2, Ld×.5, Lq×1.5, ψ×.8), and holding stale dq estimate on an omitted RACS
cycle. All closed-loop PI ports use previous completed end state. Native reference
integration shares commands, not feedback selection; ideal oracle separately
reruns closed loop. Ideal known-model agreement is not robustness. The
same-dq rotating-reference pair diagnostic is not the actual second source
command; it exposes stationary frozen-pair vs rotating-reference distinction.

Run with normalized absolute verified local PDF and a fresh output (no overwrite,
symlink/alias, intermediate or partial publication):
```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.liu_mdz_moving_epoch \
  --pdf "$ABS_LOCAL_PDF" --output "$FRESH_ABS_RESULT"
OEAL_LIU_MOVING_PDF="$ABS_LOCAL_PDF" OEAL_LIU_MOVING_RESULT="$FRESH_ABS_RESULT" \
  PYTHONPATH=src:.:tests OPENBLAS_NUM_THREADS=1 python -m unittest discover \
  -s tests -p test_liu_mdz_moving_epoch.py
```
The dedicated tests run with essential NumPy only, no SciPy, Pillow or PDF
parser dependency. Exact PDF SHA/size and eight existing core pins checked
before execution. The result is a deterministic aggregate-only private receipt.
Neither original full closed-loop performance, original measurements nor
independent hardware/scientific acceptance follow from this test.

Reviewed result SHA-256
72169a715fb9628069b7feee9cab9ca34ee8e5f84ca0ede4486cc545ccad419f.
20 native runs complete 12,000 periods, 84,000 segments, 168,000 half-holds
(672,000 actual RK4 substeps); 19,308 samples, 2,346 omitted cycles, 40 PI
clip occurrences. One 48 V high-speed condition rejects before any period.
All native vs independent max residual 3.023e-12 A, independent phase
projection 6.218e-15 A, source compiler debt difference zero, physical
mean error 2.930e-14 V; aperture separation 6.928–24.930 μs, max condition
1.85143. Frozen stationary pair residual ≤5.56e-17 pu, but hypothetical
same-dq rotating pair residual 0.02556 pu.

At 150/1000 rpm respectively, IDCS lifted RMS reconstruction ~2.27e-15 /
5.41e-14 A; mixed-epoch .07624/.04668 A; stale-angle .02038/.15217 A;
model-mismatch .18079/.16234 A. RACS lifted ~2.91e-15/9.29e-14 A, including
an ideal known-model omitted cycle; held omitted estimates .14355/.07304 A
RMS *on omitted cycles*, while model mismatch yields .06775/.34557 A RMS
on omitted cycles. One final pending compensation not executed in 150 rpm
hold-omitted branch retained; no backward completion. RACS ideal q tracking
.12250/.28692 A RMS versus IDCS .13691/.26059. At 1000 rpm RACS mixed q tracking
.25772 A is lower than exact lifted .28692 despite worse reconstruction, a
counterexample to sorting controller quality solely by reconstruction accuracy.
No source hardware/THD claim and no universal controller recommendation.
