# Lizarraga measured-input firmware command/driver-policy replay

Existing DOI 10.3390/eng7080397, author public MIT repository
https://github.com/lizarragaxyz/Closed-Loop-Learning-Based-PID-Tuning-for-DC-Motor-Actuators,
exact commit 8c74893a15c2c110e880d41eabd0d648bd2dcc93.
Official Git tree response SHA256
9c50ec1091b2f17327b7398c6a63f0e444b314b679233be0863e59cc1081d1a6.
The complete tree is nontruncated; verify each selected file size
and Git blob digest from that pinned response, and prior SHA/Git pins
for the same 20 June logs/checkpoint. Exact code, 28 experiment MATs,
2 generation1 state MATs, README/data README/LICENSE and host
acquisition/learning source are operator-local; no raw redistribution.

Distinct from prior 20-cohort cost/penalty rejection replay: this is
the logged *controller command* reconstruction from contemporaneous
measured encoder/reference inputs, no mechanical plant fit, no
cost re-evaluation or additional experiment. First generation files
only: 20 June supplementary DC campaign logs plus all eight April
first nominal campaign logs, two disjoint folders. Unique source
requested gain vectors match all 20/8 checkpoint candidate rows,
no best-fit/optimizer or cherry-picking. The author data README
specifically distinguishes nominal 60-generation folder, supplementary
DC and validation folders and says later generation file counts
vary; the exact paper 60×8 realization is not resolved. Do not call
these 28 logs the published campaign, and do not claim experimental
success: all 28 checkpoint acquisition flags true but P≥Jfail,
20/20 June and 3/8 April exceed checkpoint absolute position135 degrees.
No claim of exact cause of all other penalties.

Source firmware TunePID_L298N, C.ino/G.ino/H.ino/R.ino/sampling.ino/
experiment.ino/cmds.ino/TunePID_L298N.ino at pinned commit.
Actual RUN formatted with six decimal floats, sscanf float conversion,
ACK recorded rounded metadata, 25ms tick/CPR1336/direction−1/deadband.5°,
90° step at500ms,3000ms final, 121 recorded samples.
Reconstruct exact float32 signed encoder-count position using DPP=360/CPR
and unique nearest integer count within six-decimal serial aperture
(the full actual encoder integer and tick jitter are not logged).
Reference quantized in float32 to same DPP. Validate source RUN and
ACK fields, complete scheduled timestamps and initial DATA u=0
(no controller update), all 120 subsequent samples.
No parameter fitting or retiming. Source C positional PID computes
proportional, finite-difference derivative, trial integral, conditional
antiwindup, saturation ±255, roundf then cast; source Policy runs
*after* C and resets state/stops driver if |e|<.5°, then logged DATA
retains the pre-policy u. Therefore logged u is not actual bridge
PWM, terminal voltage, current, torque or power. The initial zero is a forced log marker, with no C/Policy, not a
measured bridge command. Effective output is strictly code-conditional
post-Policy, pre-finish signed driver command only. At the 3000ms
terminal row the source immediately stops; no subsequent hold or
terminal PWM is inferred. Source PWM is 1kHz/8bit, distinct from 25ms
control/log schedule. No real GPIO, PWM or load actuation.

Independent two paths: explicit binary32 Python scalar recurrence
with each operation rounded; compile reviewed original C.ino
source into a temporary host C++ harness (-O0, no fast-math/FMA)
with mocked stop_G/G and LED only. No firmware upload, hardware,
external communication or arbitrary firmware execution. Other
source files checked but not executed. Exact command and inferred
post-policy output match between Python and host C for all 3388
recorded values (3360 actual controller updates, 28 initial DATA
zero rows). They also explain every recorded pre-policy integer command:
0/2420 June,0/968 April mismatches. Reconstructed encoder y differs
at most5.000002e-7 degrees, reference≤3.7061e-7 degrees. This is
conditional evidence of the current repository recurrence, not a proof
of actual author compiled historical firmware image/compiler flags.

June cohort saturates/holds integral for2020 ticks, only380 deadband
ticks; no observed nonzero pre/post-policy difference. Same measured
data negative branches stale y has2 mismatches up to25 counts,
ignoring deadband reset and unconditional integrator have0 each.
Thus these saturated divergent cases cannot distinguish those
semantics, even with exact command match. In separate April cohort
the correct recurrence remains exact, 394 deadband ticks,
67 held integrator ticks, 138 pre/post-policy differences (max38
counts). Treating logged u as post-policy driver command is rejected.
Stale y causes546 mismatches (max403), ignored deadband reset367
(max6), unconditional integrator277 (max42). These wrong models
receive the *same measured inputs*, do not simulate a new plant,
and test sensitivity/causal semantics rather than controller
robustness, stability or identified physical delay. No physical
hardware/protection/closed-loop numerical acceptance.

Normal replay uses optional SciPy MAT reader and host C++ compiler,
both offline. Minimal runs verify exact source Git blobs, math/guard
and frozen aggregate without optional MAT/C++ actual full replay.
No original MAT/raw serial lines or reconstructed time series exported;
only per-log counts, hashes and aggregate discrepancy summary.
Atomic exclusive output, exact bounded verify-only replay, trusted
non-concurrently modified checkout.

```sh
PYTHONPATH=src:. python -m benchmarks.lizarraga_firmware_replay \
 /private/exact-author-source --out /private/fresh.json
# same with --verify-only regenerates byte-exact aggregate
OEAL_LIZARRAGA_FIRMWARE_SOURCE=/private/exact-author-source \
 OEAL_LIZARRAGA_FIRMWARE_RESULT=/private/fresh.json PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_lizarraga_firmware_replay.py
```
Reviewed result SHA256
9ae8a19a4d44cf62bd23168f8011aa30f07abd854e9fcf5122389beb379200ef.
