# Lin et al. high-speed hybrid ADRC rotor flux observer: conditional diagnostic

Zhanyi Lin, Shi Jin, Hao Wang, Fengge Zhang. Scientific Reports 16:11269,
27 February 2026, DOI 10.1038/s41598-026-41212-z. Exact published indexed text
in PMC13049048; official PMC PDF URL returned HTML and direct publisher PDF
503, no original PDF bytes or graphics acquired. Source note SHA pins
independent mathematical notes, not original PDF. Data Availability explicitly
states confidential industrial prototype data under NDA; no author outreach.

Table2 gives 100 kW, 20,000 rpm, 2 pole pairs, R=.00703Ω, Ld=Lq=.204 mH,
420.8 A (not bound peak/rms convention); PWM, current and observer 4 kHz.
Source text reports observer and controller bandwidths 800/80 rad/s; use
candidate bandwidth mapping beta1=1600/s, beta2=640000/s² and Kp=80/s.
Actual gain realization and b0 not confirmed; choose ideal b0=1 per model.
PM flux .05 Wb is an illustrative parameter because actual flux not reported;
inertia .001 is unused in fixed-speed electrical projection. No VDC.
The current/voltage traces are independent synthetic 0/70 A steady dq and
bounded rich targets; not author waveforms, rated current or feedback control.
Six native traces (7000/8000/20000 rpm), each 240 holds, OEAL fixed-speed
RK4 8 substeps versus independent stationary alpha/beta state exponential;
repeat 16 substeps on same inputs/state for local numerical convergence.

Eq7/13/30 generated algebra uses checked magnitude supplied by hypot; no
unsupported sqrt expression or zero magnitude/gain accepted. Eq29 uses
voltage, current and difference, with units V, A, Wb respectively. Compiler
comparison separately records flux increments Wb and disturbance z2
increments V. Eq24–26 full simultaneous RK4, Eq29–32 HY adds linear increment
to nonlinear-only RK4 started at old state; Eq31 notation T_n chosen Ts for
same-period diagnostic, not proof of source intended typo. Source Eq22–23
called Tustin explicitly averages previously computed derivatives; this is
not implicit trapezoidal integration or a bilinear map. Keep literal explicit
branch, never infer the author used this implementation in actual DSP.

For constant held external forcing a, leading omitted HY/full cross term
is h²/2 G'(X)a, independently finite-differenced. Compare against independent
64-substep explicit midpoint solution of the same held-port nonlinear ODE,
separately for flux and ESO voltage. No global fourth-order equivalence claim.
The four halving steps show local difference; full RK4 is locally closer to
fine held-port solution. In contrast, an endpoint oracle flux increment can
be exactly recovered by HY/Euler when initialized perfectly and correction
zero; applying full-stage nonlinear correction during the straight chord can
alter this endpoint. This is not a contradiction: held forcing trajectory and
known exact flux endpoint are distinct objectives.

Each trace has four timing/parameter ports and four integrators (96 repeated
observer conditions, 239 evaluated transitions each). **Paired end-current**
uses previous interval terminal voltage and corresponding observed current
increment, end-current resistive approximation; stamp output at transition
end. **Literal next-voltage** uses newly issued next voltage with previous
current increment, following the source index pattern if timing interpreted
literally, not claiming the paper actually has this mismatch. Also report
one-tick-later output label to avoid hiding ambiguous timestamp convention.
**Oracle** exact flux increment derived from known true rotating PM state,
not a physical measurement. **Double R/L** applies 100% nominal mismatch only.
Known speed/angle used to generate data, observer output not connected to FOC.
No proof of observer stability or source closed-loop performance; all 96 took
finite steps in the guard domain, even where phase RMS is unacceptable.

Table3 author measured PI Euler 7000 rpm/17, Tustin 8000/15, RK4 and HY
20000/6; ADRC HY >20000/6 as reported. Actual waveforms unavailable. Table1
ADRC counts add/sub,mul,div,sqrt,abs: RK4 60,100,20,4,4; HY 58,70,12,4,4.
30% multiplication reduction is not 30% all operations or execution-time
reduction; unweighted count difference 21.28%, not CPU cycles. Author HY
18.5 µs at 4kHz/200MHz, not measured locally. No original hardware claim.

`PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.frontier_lin_hybrid_observer`.
No optional dependencies beyond existing NumPy native path; no raw data or
source text redistribution.
