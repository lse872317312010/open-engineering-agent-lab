# Zhou 2026 low-speed I/F: Table10 source current labels and conditional native load steps

Existing DOI 10.3390/electronics15194502, exact CC BY publisher VOR, 47 pages,
74,978,292 bytes SHA 5976879ea5eb7824f5660a9194b067a6e913576ea6932af3377073cd851e99e2.
The existing strict importer cap still refuses this PDF; exact derived
page 12–16,30,38–39 text digests and source anchors are independently
pinned, no cleaned source, raw data or figure redistribution. Distinct
from prior `zhou_variable_flux` 1200 rpm fixed-speed observer gate.

Source §3.6 Table10 reports conventional/proposed I/F comparisons with
common current limit15A, virtual iq* initialized10A and id*=0, maximum
reference speed450rpm, load .2→.4 at2s, .4→.6 at4s, .6→.4 at6s.
The conventional text additionally describes an adopted 15-A setting,
not necessarily the initial 10-A command. Reported speed overshoot and
settling labels are not reconstructed; source definition and actual
sampling/trace are unavailable. Proposed pair 13.6 and10.3 A at .6Nm
would be simultaneous norm17.0602 A ([16.9901,17.1302] with rounding
±.05A per coordinate), exceeding conditional amplitude-invariant 15A
peak but inside a 15A RMS→peak interpretation. If q is actual rotor q
the nominal SPMSM torque is .455775Nm, less than the .600471 Nm demand
at conditional450rpm including source viscous damping. If coordinates
are virtual, torque uses Eq33; if display values refer to different
epochs, a paired norm need not describe one measurement. These
arithmetic gates do not prove actual current limit violation, author's
coordinate convention or error. Table10 'Lost sync.' labels are source
reported results, not current benchmark outcome.

Native conditional model: Table5 R=.035Ω, Ld=Lq=.085mH, PM=.0059Wb, p5,
J=1e−4kg m², B=1e−5Nm s/rad, 24V; PI .22/90.55 interpreted in SI,
100µs source current clock. Use existing radial PI with 15A *reference*
amplitude cap, ideal linear voltage circle 24/√3, back-calculation
rate2600/s (engineering choice), no guessed decoupling/compensation.
Constant virtual electrical speed corresponding to450rpm is a
conditional choice, not recovered startup/actual trajectory. Begin
at calculated positive stable ideal synchronous equilibrium for .2Nm,
with PI integral initialized to required equilibrium voltage in the
virtual coordinate. Physical rotor speed evolves freely with exact
source inertia and viscous term. At each tick current is transformed
from actual rotor dq to the virtual frame; command PI in virtual
coordinates, convert to stationary alpha/beta at issue time and hold
for one source period. Native rotor dq PMSM RK4 one step per hold.
Independent Eq33 coordinate/torque, and source Eq34 virtual-frame
dynamics integrated using eight substeps for each selected local
reference: same applied command and actual accepted starting state,
not an independent adaptive control trajectory. Reference checked first
five ticks of each load interval and every100 ticks. Compare own units
separately, no mixed norm.

Fixed q*10, fixed q*15, and oracle schedule
max(10,(true applied load+B*WM)/(Kt*.9)) through the same 15A reference
cap, with the .9 factor fixed as a declared torque reserve test,
**not** source adaptive schedule or known source Kc/Kω/HPF/LPF gain.
No source compensation filter or load estimator inferred. Ideal Eq35
steady synchronous ratio and reduced effective potential barrier
U(delta)=−Kt·I·cos(delta)−(TL+B·WM)·delta, starting from old ideal
equilibrium at zero relative speed, separately assess new forward
saddle. Negative gap means energy at or above barrier, not proof of
slip. Positive gap is a sufficient reduced ideal-current local
energy separation with nonnegative damping; cannot transfer to the
actual current loop. Fixed10 .2→.4 negative gap, fixed15 .2→.4
positive and .4→.6 negative, oracle .2→.4 negative. Subsequent
hypothetical equilibria when a prior branch already slipped are not
native observations.

Conditional observation through7s only if no stop. Unwrapped
power angle excursion ±2π from initial flags a *conditional*
phase-slip stop; first excursion outside [0,π/2] separately records
stable region exit, not author loss-synchronism criterion. Stop
for actual current >30A or |speed|>1800rpm (engineering domain).
No artificial current clamp in physical state; count actual norm >
15A+1e−8 numerical comparison and >15A×1.01 material sensitivity.
The command/reference cap is not proof of physical current limit.
Record speed max/min/deviation about chosen 450rpm, operational
±2% sustained entry within each observation window and terminal
load/torque. This ±2% duration and max deviation are not sourced
Table10 metrics.

Actual 81,667 accepted ticks: fixed10 20,525 and phase-slip stop
2.0525s; fixed15 40,608 and phase-slip4.0608s; oracle20,534 and
phase-slip2.0534s. The later source load steps not reached remain
unobserved (no synthetic completion). All three fail the defined
conditional slip criterion. No voltage clips; fixed15 actual
peak19.5208A above command cap; no author failure inferred. Local
independent coordinate/hold max current <5e−8 A, speed <3e−7
electrical rad/s, delta <4e−10rad. The source frequency compensation
could modify damping; this conditional PI-only experiment cannot
establish the author's adaptive algorithm performance or source
numerical reproduction, full scientific or hardware acceptance.

Trusted operator-local nonconcurrent workspace, exact PDF and
dependencies; one derived JSON, canonical distinct parent outside
source directory, no overwrite, full write check, stage fsync and
hard-link publication/cleanup, bounded existing-byte verify-only.
Not adversarial rename or power-loss proof.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.zhou_if_load_scope \
 --pdf /authorized/actual.pdf --output /separate/absolute/new.json
# repeat with --verify-only for exact direct replay
PYTHONPATH=src:.:tests OPENBLAS_NUM_THREADS=1 OEAL_ZHOU_IF_PDF=/authorized/actual.pdf \
 OEAL_ZHOU_IF_RESULT=/separate/absolute/new.json \
 python -m unittest test_zhou_if_load_scope
```
