# Wróbel et al. Fig. 7 source-conditioned mechanical feedback gate

DOI [10.3390/en18236113](https://www.mdpi.com/1996-1073/18/23/6113),
Energies 2025, 18, 6113, exact CC BY 4.0 publisher PDF 13 pages
SHA256 8345b083462ffa8d2d33f2b5dea4b4e3c4914bb245d3b9cdd42b2bd6de342997
(4,145,391 bytes). No PDF redistribution. Source pp. 7 and 9–11:
simulation Euler 500 µs; experimental rig normalized time constants
.203/.203/.0026 s; Fig7 simulation duration 1 s, displayed reference ≈.75 pu,
load torque ≈.75 pu starting .5 s; source horizon N10/Nc2, a=.7,p=75,
single initial estimate [0,0,1.5,1.5], bank [0,0,-1.5,-1.5],
[0,0,1.5,1.5], [0,0,2,2]. Zero plant state. Source reports ≈.1 s rise
advantage, no definition or original data. Fig7 electromechanical torque
display clipping near ±1.5 pu, text explicitly states shaft limit 1.5 pu.
Source clock only identifies simulation solver, not real controller period.
Applying these normalized parameters and sampled-control period to Fig7
simulation is a conditional interpretation, not an identified physical rig.

This extends the earlier Track F synthetic 5 ms finite-alphabet witness.
Native joint_rhs and rk4 use normalized pseudo-units, not SI motor parameters.
Explicit separate Euler integrator follows source simulation solver.
We use common 500 µs control/observer clock, Euler prediction,
two continuous moves held after second, positive load opposes rotation.
Q diagonal (3,6,.5), R=.03 inherited as illustrative weight ratio;
quadratic stage target [.75,.75,0] and increment cost are engineering choices,
not optimized paper settings. Source Q/R and explicit-region map, terminal
ingredients and infeasibility handling unspecified. SLSQP with analytical
gradient and linear inequalities, independent KKT residual and separate
minimum-common-slack linear program certify only this conditional problem;
no fallback command after infeasibility. Speed/shaft and command ±1.5 pu.
All accepted sample rows retained, no invented source trace.

The three source initial estimation errors are collinear; in matched model
before load change, any equal-input Euler observer error propagates as
(I+T(A-KC)) e. Pole-polynomial test independent; static weights [.5,.5,0]
cancel all initial errors exactly, a mathematical witness not author weighting.
Equation 20's normalization alone does not identify the time-dependent
weights. For conditional bank compare equal weights vs exponentially leaky
memory .995, exponent1, positive denominator regularizer1e-5; these are
explicitly not recovered gamma/M/beta/window. The load discontinuity is
unmeasured except in ideal/direct state feedback. Independent exact matrix
flow checks each native RK4 interval; independent error recurrence checks
Euler update. No new solver or Clarke/Park/PMSM claim: this is a DC
two-mass normalized mechanical model with ideal command torque, not hardware.

Expected actual result: ideal Euler/RK4 pass all 2000 periods. Conditional
single and equal-bank fail at 42–46 ms; memory bank fails Euler at 45.5 ms
but completes RK4 with ≈0.1935/.176 s motor/load first-90%-stays-until-load
rise witness (not source definition). LP positive common slacks establish
infeasibility under these choices (not practical infeasibility of source).
No full scientific/hardware gate or author fault inference. Exact author
weights/explicit MPC, initial reset and update epochs, commands and traces
remain necessary.

Execute from repo root with normal NumPy/SciPy installed:
```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.wrobel_figure7 \
  --source-pdf /authorized/paper.pdf --out /private/fresh-folder
OEAL_WROBEL_PDF=/authorized/paper.pdf PYTHONPATH=src:. \
  OPENBLAS_NUM_THREADS=1 python -m unittest discover -s tests -p test_wrobel_figure7.py
```
No SciPy import at module import; source guard and analytic tests run
without optional SciPy. Receipt identifies result bytes and source PDF.
