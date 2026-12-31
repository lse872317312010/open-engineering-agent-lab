# Wróbel first-layer observer common measured-speed perturbation

DOI 10.3390/en18236113, exact CC BY 4.0 publisher VOR 13 pp, 4,145,391 bytes
SHA256 8345b083462ffa8d2d33f2b5dea4b4e3c4914bb245d3b9cdd42b2bd6de342997.
Eq11–18 first-layer observer, a=.7, p=120/s in Fig4 simulation, p=75/s in
Fig7 stand-related scenario; Section6 states simulation Euler500µs,
stand T1/T2/Tc=.203/.203/.0026s. Applying these stand time constants to
p120 is a conditional hypothesis, not source Fig4 parameter identification.
This diagnostic is independent of unavailable Q/R, explicit MPC region,
adaptive fusion parameters and actual sensor noise. No new source waveform.

For measured speed y=w1+n, common additive noise perturbation between
two first-layer observations with identical old-state matrices and issued
torque holds satisfies δxhat[k+1]=(I+h(A−KC))δxhat[k]+h K n[k].
Hence H(z)=(zI−F)^−1 hK from old measured noise to old estimated state.
The independent dual Ackermann coefficient calculation provides K separately
from the existing Eq11–18 generated OEAL observer. Synthetic additive
.001 p.u. peak speed noise, 10/100/500Hz predeclared coherent single periods
at the 500µs model clock; these frequencies are not source experimental
noise or sampling spectra. Initialize only the noisy-minus-clean difference
at real periodic steady state; the clean observers retain source initial
bank values, so no transient or convergence claimed. For each run the
same ideal native mechanical plant (zero initial state, zero load, .05 p.u.
held drive, fixed 500µs RK4) supplies the actual latest motor speed.
Reference independent forced oscillator checks the shared native plant.
RK4 plant is a numerical reference choice, not source Euler plant; its
common trajectory cancels in the observer difference. Three source bank
initial states, three variants clean/current noise/old noise, all generated
observer updates use the old measured speed and same issued command.
448 native plant intervals, 4032 compiled first-layer updates.

For a common forced noise component δxhat, any common fixed nonnegative
unit-sum weights preserve that component. Actual [.2,.5,.3] illustrative
fixed blend gives direct coherent demodulation matching the independent
resolvent; does not establish author adaptive fusion response (weights
may themselves change with noise and change transient components).
One tick delayed noise only, not stale physical speed, has the same
magnitude and −360/count degrees phase relative to current perturbation:
At10/100/500Hz phase1.8/18/90 degrees. Mistaken current-epoch
complex comparison disagrees, so phase cannot be omitted.

Gains are estimated output p.u. per input motor-speed p.u., not measured
noise levels. For p75 at10/100/500Hz, load-torque-estimate magnitude
.957499/5.663631/1.263199; p120 conditional stand1.297262/38.388644/
8.543787. Shaft estimates at10Hz are 13.535689 and12.921728, so higher p
does not uniformly increase every component across frequencies.
At100Hz load-torque gain grows by more than6×; no noise PSD, actual
author sensor magnitude or hardware noise consequence is inferred.
Independent response max difference8.36e−13 p.u./p.u., native plant
9.05e−10 p.u., bank common difference2.71e−15 p.u. No repeated Fig7
optimization, Fig4/5 traces, Table2 MAEs, constraint sweeps or hardware.

```sh
PYTHONPATH=src:. python -m benchmarks.wrobel_observer_noise_transfer --pdf /authorized/source.pdf --output /new/result.json
```
Exact source/runtime pins and exclusive atomic result publication. No original
source images, waveform data or feedback performance approval.
