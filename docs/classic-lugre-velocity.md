# LuGre Eq.15 velocity control (classic 6.1)

Exact source: Canudas de Wit et al., [DOI 10.1109/9.376053](https://doi.org/10.1109/9.376053).
Original PDF SHA-256 `f9916aa030348ae2eb2a42b29b05b179f9a89a8eda47881f7ef26136fe5cfc7a`.
Table I, printed p421: sigma0=100000 N/m, sigma1=sqrt(100000) N s/m,
sigma2=.4 N s/m, Fc=1 N, Fs=1.5 N, vs=.001 m/s. Unit mass is the
source Fig.8/general numerical example, not identified hardware. Printed
p424 Eq.15 and Theorem 2 separately present velocity feedback and require
strictly positive-real G(s)=(sigma1*s+sigma0)/(m*s+H(s)).
Previous work verified the source Fig.8 position PID and Eq.12–14
position observer; this adapter is specifically Eq.15 **velocity**, not
Fig.8 or a repeated position-observer test.

The paper gives no numerical velocity test waveform, gain H/k, sensor
accuracy, observer initial state or sampled implementation. We use a
smooth reversing 3 mm/s peak-bound reference with zero-start/stop
envelope, H=100 Ns/m, k=.5, x=v=zhat=0, z=5 um and 3 s horizon,
all explicit designer fixtures, not claimed author settings. The
reference crosses the Stribeck velocity scale. Native RK4 with
100-us maximum steps integrates the source equations. In the nominal
continuous case define delta=z-zhat, e=v-vd and r=e+sigma1/m*delta.
Then
```
rdot = -H/m*r - B*delta
B = sigma0/m - H*sigma1/m^2 > 0
deltadot = -a(v)*delta + k*e
V = r^2/B + delta^2/k
Vdot = -(2*H/(m*B))*r^2 - 2*(a(v)/k+sigma1/m)*delta^2
a(v)=abs(v)/g(v)
```
This gives a direct storage identity for the declared constant H
fixture; the independent transformed error system is integrated with
SciPy DOP853 and mapped to physical states. It does not prove general
H(s), sampled control or parameter uncertainty. The negative
continuous cases use independent adaptive integration of the same
physical equations, not additional theoretical witnesses.

For the sampled adapter, sensed velocity and reference are sampled at
period start, held as observer inputs and actuator force is held over
the next step. Existing OEAL compiled classic_lugre 100-us exact
held-velocity component is composed over the sample period; the
correction -k*e is superimposed using exact scalar held-input integral.
Force uses the old observer bristle state and corrected slope. The
composition is compared with the independently expressed direct
held-input solution. Plant is integrated by the existing OEAL RK4
function, with one half-step confirmation condition. Sampled trials
are outside the paper's continuous theorem. Velocity sensor offset
and Coulomb/static scale mismatch are separate hypothetical cases.
No actuator limit is imposed, and the source model adapter validity
cap abs(v_measured)<=.5 m/s is a **laboratory fixture range**, not a
physical safety threshold. Crossing it stops a trial and is retained.

Reproduce (requires authorized original PDF and SciPy):
```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_lugre_velocity \
  --source-pdf "$OEAL_LUGRE_PDF" --out lugre-velocity.json
OEAL_LUGRE_PDF="$OEAL_LUGRE_PDF" PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 \
  python -m unittest discover -s tests -p test_classic_lugre_velocity.py
```

No original source waveform, hardware test, original gain claim,
parameter identification, or full scientific acceptance is reported.

## Actual conditional results

Ten completed cases, 330,000 native integration steps. Nominal continuous
tracking RMS 42.173 um/s, terminal velocity RMS 2.66e-18 m/s, storage
8.656e-11 to 5.988e-41 (unit as defined by this scaled realization).
Maximum direct storage-derivative identity difference 6.62e-24 and
largest positive numerical storage increment 2.45e-36. The independent
transformed DOP853 maximum velocity discrepancy 5.76e-11 m/s. Negative
adaptive reference same-equation numerical maximum velocity discrepancy
9.62e-9 m/s. The adaptive integrator emitted a scalar
divide warning during converged integration; all returned results were
finite and solver success was explicitly checked.

20% higher plant Fc/Fs gives transient tracking RMS 248.990 um/s
(5.90x nominal), although terminal error converges in this fixture.
A +200 um/s sensor offset gives transient RMS 182.612 um/s and
persistent final friction-estimation discrepancy -0.020000 N,
even though actual terminal speed is effectively zero (3.18e-8 m/s),
while measured residual remains about 200 um/s. Thus zero actual
speed alone does not certify observer accuracy. Removing friction
compensation yields 1060.750 um/s RMS and a nonzero final observer
estimate despite almost zero terminal speed; that observer is not
used to actuate in this branch.

Sample periods 0.1/1/5/10 ms give RMS 41.949/40.856/78.916/911.840
um/s respectively. At 10 ms the peak is 3.818 mm/s with near-zero
terminal speed; terminal-only screening misses this failure. The 1 ms
plant half-step comparison gives RMS difference 3.36e-12 m/s;
maximum compiled force difference 6.67e-16 N and exact held observer
state discrepancy 1.38e-19 m. Sampled +200 um/s bias repeats the
final -0.020000 N force discrepancy. Sampled force error compares
the true endpoint force against the estimate held from the final
period start, not a simultaneous recomputed observer endpoint.
No original raw experimental outcome is available for Eq.15.
