# Han 2009 complete nonlinear ADRC scoped assembly (classic 2.4)

Exact source: [DOI 10.1109/TIE.2008.2011621](https://doi.org/10.1109/TIE.2008.2011621),
IEEE TIE 56(3), 2009, PDF SHA-256
`998033a7bb6c45cc25f52f9181d655ad678179b810473bfd318934c42c282e51`.
Printed pp.901–903 Eq.11,18,19,22/23,26 and Fig.2. Prior OEAL evidence
verified the TD finite-step reachability and the separate *linear*
Eq.22/24 ESO, not the full nonlinear Eq.26. This adapter assembles
the source TD, nonlinear fal innovation, ESO, nonlinear fhan feedback
and disturbance cancellation with an explicit native normalized
plant. It is not an original motor or author numerical trajectory.

Source Eq.19 permits a general second-order SISO model. In the
declared normalized case `xdot=v; vdot=b*u+F(t)`, source Eq.23
describes `F(t)=gamma*sign(sin((.001/h)*t))`. Set gamma=b=1 and
initial states zero, reference step 0→1 at 0.2 s, duration 8 s,
r0=r=20, c=1, h=.002 s (one .001 s sensitivity),
h1=4h (one 20h sensitivity). The paper describes h1 at least 4h
and b0 approximately b within ±50%; the three hypotheses are
b0=.5,1,1.5. The trial choices are declared, not author identified
settings. No output scale, motor parameters, author actual
F(t) magnitude, complete reference or control limits reported.

Source Eq.26 prints old-state discrete ESO gains β01=1,
β02=1/(2 sqrt(h)), β03=2/(25 h^1.2), fal exponents .5/.25,
δ=h. Eq.18 boundary condition is written with x though the
function argument is e, interpreted here as |e|. Independent
piecewise fhan and fal calculations cross-check local state
transitions; reuse existing audited fhan from
`benchmarks.classic_han_td_reachability`. The printed Eq.11
d=h*r² and dimensionally consistent d=h²*r branches remain
separate, not a declared author correction.

The source listing updates TD/ESO before calculating u but its
ESO uses u, so there is an unresolved sample/application epoch.
"listed" uses the previously applied command in ESO and new
TD/ESO states to command current hold. "predict" uses old states
for the command, current applied force for the forward observer
update; both are explicit simultaneous old-state assignments
within each update. Eq.26 control sign is exactly
`u=-(fhan(e1,c*e2,r,h1)+z3)/b0`, where e=v−z.
No assumed authoritative author scheduling. Two engineering
negative branches impose an otherwise unspecified ±2 command
limit and compare actual applied vs raw unclipped observer input
in the predict branch; not an author-imposed saturation policy.

The OEAL native RK4 plant holds the command and splits each
interval at any known disturbance sign event. Independent
same-input plant exact constant acceleration recurrence checks
position and velocity separately; an independent full closed
loop uses alternate scalar controller algebra with separately
evolved plant, state and control. Local arithmetic agreement
does not prove trajectory insensitivity. Disturbance error
compares updated z3 to the effective disturbance F+(b−b0)u
at the declared endpoint/held-input relation. The RMS of
trajectory error against the raw reference includes TD transient;
separate RMS against TD trajectory is also reported. The final
one-second RMS is null for incomplete trials. A normalized
absolute state magnitude >1000 stops a case; this arbitrary
numerical scope guard is not a physical safety constraint.

## Actual conditional results

16 cases; 65,206 controller ticks and 65,222 native integration
segments. Fifteen trials reach 8 seconds; one negative branch
halts at 2.412 seconds. Native same-input independent position and
velocity differences max 2.58e-13 normalized displacement and
2.38e-15 normalized displacement/s. Local independent transition
maximum absolute numeric component discrepancy 6.94e-12 (mixed
normalized component units; per-component data in result).

Nominal b0=b, predict clock, printed d: raw-reference RMS .863644,
last-second RMS .741480, final TD .220348 and plant .490207.
Dimensionally consistent d: raw-reference RMS .148001,
TD-reference RMS .015806, terminal RMS 1.90e-16 and final TD/plant
both 1.0. These are conditional witnesses for the tested scales,
not a source typographic error adjudication. With b0=.5, dimensional
listed/predict branches have effective disturbance RMS 27.89/30.98,
tracking RMS .146979/.147142 despite near-zero terminal position
tracking error. The dimensional **listed/b0=.5 independently evolved
closed-loop replay does not match**: numerical local agreement and
same-applied-input plant agreement coexist with max closed-loop
position/speed differences .000653/.225650 and command difference
104.653. This failed trajectory gate is retained; no general stability
or floating-point robustness inference. The separate predict branch
same b0 gives small independent differences; not permission to discard
the literal clock interpretation.

At h1=20h nominal raw tracking RMS .153120, at h=.001/.004 h1
RMS .147011. Saturation ±2 with actual input feedback completes
but raw tracking RMS 1.326200, terminal RMS .180382, 3895 clipped
ticks. Feeding raw unclipped command to observer aborts after
1206 ticks, 1104 clipped, 2.412 s, peak raw demand 1019.017,
terminal RMS unavailable. This is a negative under a new actuator
assumption, not failure claimed for the original source experiment.

Reproduce with authorized exact PDF:
```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_han_full_adrc \
  --source-pdf "$OEAL_HAN_PDF" --out han-full-adrc.json
OEAL_HAN_PDF="$OEAL_HAN_PDF" PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 \
  python -m unittest discover -s tests -p test_classic_han_full_adrc.py -v
```

Original numeric reference/plant/γ, source d and update-epoch
clarification, actuator/sensor/noise conditions and actual hardware
traces remain unavailable. No full scientific or independent hardware
acceptance.
