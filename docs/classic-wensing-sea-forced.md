# Wensing classical8.2 source-defined series elastic torque-to-force dynamics

Exact author proof DOI10.1109/TRO.2016.2640183, 4,871,537 bytes,
SHA256 839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4.
Section III-A Fig2(b)/Fig4 and Eq14–20. Prior frequency-only generated
checks and rigid unilateral drop evidence, Fig11 measured step, Fig13–15
force tracking remain separate and unchanged. No source raster used,
no source figures or raw data redistributed. Fig4 source is a numerical
model, not experimental data.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_wensing_sea_forced \
 --pdf /absolute/exact-author-proof.pdf --output /absolute/fresh-result.json
PYTHONPATH=src:. OEAL_WENSING_SEA_PDF=/absolute/exact-author-proof.pdf \
 python -m unittest discover -s tests -p test_classic_wensing_sea_forced.py
```

Source q=[yb,theta,theta_m], y_l=yb+r theta. Incremental about gravity-loaded
configuration, no gravitational transient. Source T gives H with top-left
[[mb+ml,r ml],[r ml,r² ml]], independent rotor inertia I. Source V gives
K=ki JᵀJ+ks aᵀa with J=[1,r,0], a=[0,-1,1]. Source drive S=[0,0,1],
F=ki Jq; use the signed linear attached spring, not unilateral contact or
real moving leg. Numerical experiment integrates H qdd=S τ−Kq and
Wdot=τ Sᵀqdot; no damping, saturation, clock or real controller inferred.
Use Fig4 mb32kg, ml3kg, I=.01kg m², r=.1m, ki=1e6N/m; source approximate
mechanism. ks10/70/1000/1e5 Nm/rad (70 explicit prose; decade cases in
source Fig4 model range). Commands explicitly new conditional choices:
1 Nm step and 1 Nm sine at half lower mode, two lower-mode periods,
80/160 time intervals per upper-mode period, exact actual source command
and numerical clock unknown. No source experimental step claim.

Independent Eq16 transfer:
N=ks r ki mb; alpha=I r² mb ml;
beta=ks(I mb+I ml+r² mb ml)+I r² ki mb; gamma=ks ki(mb r²+I).
F/τ=N/[alpha(s²+w1²)(s²+w2²)].
Closed form step via partial fractions cosines; sine via independent
oscillator convolution (source poles nonresonant at declared half low
mode). Existing OEAL compiler and independent mass-normalized matrix
modal check. No new solver: use existing OEAL RK4.
DC gain N/gamma is a transfer ratio, not settling of undamped step.
Source printed rigid79.7Hz vs computed79.8806249Hz stays failed strict
0.1Hz gate; source ks70 printed13.5Hz vs computed13.4742074Hz.
Source parameters approximate, no attribution of author error or source
9Hz LQR / experimental 20kHz controller reproduction.

The missing zero mode matters: z=[-r,1,1], Kz≈0, Jz=0, zᵀS=1.
Eq16 cancels zero-mode factors for the force output only; generalized
momentum zᵀH qdot integrates applied torque, while unobserved displacement
changes. Max zero-mode coordinate at ks10 step .232245rad conditional.
The reported amplitude is for this source reduced model, not a real
joint travel specification. Verify native energy balance E=0.5(vᵀHv+qᵀKq)
and actual input work, and zero-mode momentum against analytic integral.
Positive/negative signed force expected; no safety or impact claim.

16 positive cases 32934 RK4 steps; wrong spring-output torque port
and opposite motor polarity add 4384, total 37318. Max fine-step actual
Eq16 force error1.3052e−6N, fine energy-work4.1204e−13J, zero-mode
momentum residual5.3402e−14Nm·s. Wrong torque at θ instead of θm gives
20.1422N error in ks70 despite valid energy closure; energy alone cannot
verify port identity. Negative motor polarity retained and matches
signed source equation. At quarter lower-mode period ks70 actual
Eq16 force9.64562N vs rigid approximation19.33269N, no monotonic rigid
error assertion. ks1e5 contrast9.80394/9.74319N at that specific time.

Exact source + native/compiler/spec/transcription hashes pinned, output
fresh/exclusive staged write. Normal/minimal 3/3 each. Replays initiated
BLAS1/9 byte-identical on reviewed runtime, aggregate SHA256
403e90017aedda6bea95695df03d0eb114b3a5945553959f5c6406957229f80b.
No author-supplied torque experiment, full publication/hardware/safety acceptance.
