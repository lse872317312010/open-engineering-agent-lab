# Long-frame encoder: causal angle replay contract

This isolated numerical benchmark follows the fixed-shadow clock scenario from
[OEAL #108](https://github.com/lse872317312010/open-engineering-agent-lab/pull/108).
It does not change the scheduler or PI or simulate a closed electrical control loop.
It tests estimator and timestamp semantics, not a vendor device, FPGA build, or tuned
servo. The two-state observer is a standard constant-velocity (CV) Kalman filter;
only the timestamp replay and acceptance fixtures are specific to OEAL.

## Fixed timing and inputs

- Time ticks are 5 ns. A Park request at each 5 µs ADC aperture may see only frames
  received by that aperture. The inverse-Park request is issued 1.2 µs after ADC
  and targets the center of the next 5 µs fixed-shadow half (+7.5 µs from ADC).
  Every 131st half in the transport holdout has a scripted extra 5 µs deferral.
  The center is an explicitly chosen model timestamp, **not** a measured inverter
  voltage centroid. Frames received between the two deadlines may affect only the
  latter request. No estimator software runtime or hardware deadline is measured.
- 30 µs physical encoder apertures with 24 µs nominal arrival latency; a separate
  transport holdout adds deterministic ±1.5 µs aperture jitter, a valid delay
  without reorder, a repeated acquisition, single and five-frame gaps, reordered
  arrival and one corrupt frame. Photon/sensor/protocol mechanics are not modeled;
  accepted frame IDs and aperture stamps are inputs. No rerunning on late data.
- Each record is wrapped electrical degrees at 10 pole pairs, from an analytic
  truth function, with seeded independent Gaussian noise (σ = 0.03° el.) and, where
  specified, invented 144th-order mechanical spatial error of 0.05° el. peak.
  No fitted spatial table. Initial angle 350° el.; total duration 5 ms.
- Before reporting any method, require three accepted fresh samples since the
  last reset. Reject broken identity, timestamps or CRC. After a gap >120 µs
  reset the estimation history; abstain if target age >120 µs. Within that domain
  nearest-wrap unwrapping is appropriate for the declared speed fixtures; this
  does not validate real device freshness or mechanical absolute position.

## Fixed comparison

- Raw two-point line and three-point quadratic use actual aperture times.
  The two-state CV filter uses angle and velocity, continuous white acceleration
  covariance, actual time deltas, and no acceleration feedforward. Estimate only
  when a new valid acquisition arrives. Tune acceleration spectral density only
  on three training fixtures (seed/speed: 11/+5000 rpm, 13/+5500 rpm, 17/−5600 rpm).
  Use the lowest density among ties on pooled squared truth error at both epochs
  after the first 400 µs. Candidate grid in deg²/µs³:
  [1e−13, 1e−12, 1e−11, 1e−10, 1e−9, 1e−8, 1e−7, 1e−6].
- No holdout refit. Separate holdouts: ±7000 rpm steady; ±300,000 rpm/s change of
  acceleration sign at +5200 rpm; stronger ±2,100,000 rpm/s pulse at +1800 rpm;
  +7000 rpm high spatial order; −6500 rpm transport impairments. Full deterministic
  inputs, chosen training score and epoch/deadline/age are retained. Score absolute
  electrical-degree P95/max for each epoch and method at common valid samples,
  and availability separately, after the first 400 µs. Also calculate true-frame
  d projection for an ideal 10 A estimated-frame q command, not actual loop error.
  Do not require a winning method or remove failed/abstained cases.
- Gates: no frame newer than the deadline in published results; exact stationary
  constant-speed prediction over a dropped middle aperture using true elapsed
  time, and 14.7° bias with the deliberately wrong nominal denominator; verify
  constant-acceleration quadratic interpolation on a nonuniform grid. Verify
  the known line/quadratic gain and coherent near-Nyquist ripple at 45 µs age,
  stale-gap restart, valid repeats, reorder, deferral and the 2.1°/10 A d-axis
  witness. Check byte-identical rerun on the same environment and save raw CSVs.
