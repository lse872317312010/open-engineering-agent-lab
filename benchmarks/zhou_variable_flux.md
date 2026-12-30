# Zhou et al. variable-step nonlinear flux observer (2026)

Source: DOI 10.3390/electronics15194502, Electronics 15(19)4502, 1 October
2026, CC BY. Exact 47-page publisher PDF 74,978,292 bytes,
SHA256 5976879ea5eb7824f5660a9194b067a6e913576ea6932af3377073cd851e99e2.
This is above the strict paper-source ingest cap; original source is rejected
and a separately reviewed typed Eq20 is compiled with its own transcription
digest. No cleaned PDF or substitute source is admitted.

Operator-local run (authorized exact PDF; no network or raw data copies):

    PYTHONPATH=src:. python -m benchmarks.zhou_variable_flux --pdf /local/source.pdf --output /local/new-result.json

Table 2 and 5: Ts 100 us, 24 V, five pole pairs, Rs 0.035 ohm,
Ld=Lq=85 uH, PM flux 0.0059 Wb, J=1e-4 kg m2, B=1e-5 Nm s/rad.
Current PI 0.22/90.55, nominal bandwidth2600 rad/s, 15 A hardware limit
(peak vs RMS convention not resolved). Source reported 1.27 Nm rated
requires 28.70 A peak in the constant amplitude-invariant model; 15 A
peak/RMS corresponds to 0.664/0.939 Nm. This is a conditional convention
or operating-limit difference, not evidence of author error.

Source Eq20-27: Euler observed flux state, bounded variable gain 40,000
to 100,000, reduction x0.8, increase x1.1, threshold 0.01 times initial
objective. At correct magnitude with opposite angle, objective zero;
at standstill with zero input this remains an equilibrium. Also zero
observer state remains zero, and if initial objective is zero the epsilon
threshold is zero, removing the near-flat gain-increase branch. These
are algebraic counterexamples to an unrestricted directional-convergence
interpretation, not a contradiction of the paper's explicitly local
medium/high-speed correction argument.

Table 11 and Table12 numerical source display are distinct simulation
and experiment reports. Absolute-error changes in Table12: source speed
20.65-25.38%, position29.48-45.71%. Treating each stated +/- extent
conservatively as a display interval, speed 3/4 and angle 2/4 have
strictly separated magnitude intervals. The remaining comparisons are
not established by these bounds alone (not an inferential confidence
test; raw data and interval definitions not independently established).

Native conditional experiment: exact source 1200 rpm and four load
step epochs 2,4.5,7,9.5s; fixed true speed, current-reference proxy
Tload/(1.5*p*psi), no mechanical acceleration/friction compensation.
Current PI uses true rotor angle, conditional circular linear voltage
limit Vdc/sqrt(3), 15 A amplitude, one-cycle stationary voltage hold
and back-calculation rate2600/s (engineering choice). Each hold uses
existing OEAL PMSM/RK4 electrical projection; independent analytic
stationary complex solution compares local next current. The observer
branches do not feed the current controller. Eq20 compiler checks
sampled alpha updates against complex recurrence. Compare actual
applied vs not-yet-applied issued voltage (wrong epoch), three initial
flux vectors, fixed high gain/compromise/adaptive same-current
objective/adaptive next-current objective. No author initial state,
exact PWM timing, speed feedback, PLL, or raw waveforms inferred.
Load-window max is conditional absolute direct flux angle error in
first 0.2s after each change; not source PLL rotor angle or speed error.

110k native held intervals, 2.64M observer updates, max local independent
current difference 8.583e-8 A, compiler difference 0 Wb, no command clamp.
All branches retained. Zero initial flux, prior-applied branch: whole
record direct angle RMS fixed/compromise/adaptive/adaptive-next
0.10304/0.14526/0.15883/0.15905 rad. Opposite initialization produces
adaptive mean gain 40001.24, versus offset init adaptive mean 50468.35
(same sample) or 62327.58 (next sample). Wrong voltage epoch typically
increases load-window errors substantially. The fixed high-gain branch
does better on this conditional proxy than the adaptive branches, unlike
the source matched speed/PLL experiment. This does not falsify their
different measurement loop or author results. No source startup / full
controller / original trace / hardware / scientific acceptance.

Receipt pins result and exact entry; no source data committed.
