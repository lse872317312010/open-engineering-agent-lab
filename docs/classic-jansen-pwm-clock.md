# Jansen 1995 Fig12 exact source clocks: conditional switched carrier witness

Authorized original institutional PDF SHA a65b45673db477028f89ed7462e42df3d7ab91af99f7b11b8cab1fab580f0c34.
Source Fig12 text describes 500 Hz high-frequency signal generation; 16 kHz sampling,
heterodyne/observer; 500 Hz IFO; 3.4 kHz PWM. Fig13 reported deadtime/low current-regulator
bandwidth distortion. The source's approximately .47Ω stator resistance and pre-modification
4.5mH combined leakage inform a conditional, fixed-angle salient two-axis RL plant. Bus100V,
carrier amplitude4V, ±5% leakage anisotropy, angle .37rad and symmetrical centered SVPWM are
not author's exact motor/inverter. No induction rotor slip/skin effect, no deadtime or
fundamental current regulator, no actual Luenberger observer or source Fig13 waveform.

Native RK4 operates at actual piecewise PWM switch/sample boundaries, with independent held
voltage exact affine transition in rotated principal axes. The average comparator uses held
SVPWM voltage. Source clocks yield 32 observer samples per injection period, 6.8 PWM periods
per injection period. First 40ms discarded; 200ms retained, 100 demodulation windows/3200 samples
per case. Negative sequence computed by multiplying α+jβ by exp(jωt) and averaging; reference
is exact continuous balanced source RL phasor. Half phase difference gives angle error modulo π,
not a closed-loop observer accuracy measurement. The direct 500Hz decimation is a deliberately
invalid comparator showing positive/negative carrier aliasing, not actual author IFO behavior.
The zero-saliency case has no defined real rotor-angle estimate even if sampled PWM leaks a
negative-sequence term. Compare command start/midpoint timestamp and half-PWM phase; no
original test acceptance or hardware validation.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_jansen_pwm_clock \
 --source-pdf "$OEAL_JANSEN_PDF" --out jansen-pwm.json
```
