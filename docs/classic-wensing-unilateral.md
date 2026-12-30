# Wensing passive impact and unilateral contact (classic 8.2)

Exact source: Wensing et al., [DOI 10.1109/TRO.2016.2640183](https://doi.org/10.1109/TRO.2016.2640183),
author proof, SHA-256
`839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4`.
Printed source Fig.2, Fig.3, Fig.4, Eq.1–4/8/13. This is a separate
passive-contact scope from earlier bilateral mechanical modal/peak
verification and Fig.11 force-step proxies. It explicitly tests what
happens **after** first compression when a foot is not bonded to ground.

Fig.3 source conditions: m_b=32 kg, r=0.1 m, k_i=1e6 N/m, initial
speed toward surface 1 m/s, zero initial displacement and zero relative
pinion velocity, passive zero actuator torque. Fig.4 approximate center
point m_l=3 kg, I=.01 kg m². Source Fig.3 leg mass/inertia parameter
ranges contain selected independent grid m_l=.3/3/10 kg and
I=.001/.01/.1 kg m². Gravity 9.81 m/s² is a declared constant.
Fig.3 is a modeled parameter study, not author factory drop data.

Use down-positive generalized coordinates q=[y_b,theta] with compression
x=Jq, J=[1,r]. The source inertia matrix is
H=[[m_b+m_l,r*m_l],[r*m_l,r²*m_l+I]]. Use g_vec=[(m_b+m_l)g,r*m_l*g].
Native OEAL RK4 integrates H*qdd=g_vec−J^T*f. The source ideal attached
Hookean spring is bilateral f=k_i*x; the new independent engineering
hypothesis for an unbonded elastic ground uses f=k_i*max(x,0).
No damping, plasticity, active control, structural modes, or real
contact geometry are inferred. The sign conversion is from upward
source coordinates to compression-positive coordinates.

Independent scalar normal oracle: m_e=m_l+m_b*I/(m_b*r²+I),
omega=sqrt(k_i/m_e); compiled existing classic_wensing frequency and
native inverse mass J*H^-1*J^T independently cross-checked.
For initial compression both models satisfy Eq.13,
`x=g/omega²*(1-cos(omega*t))+v0/omega*sin(omega*t)`.
First positive peak force
`m_e*g + sqrt((m_e*g)^2 + k_i*m_e*v0^2)`.
The source bilateral force may then turn negative; this is an
attached-spring model, not an error in the author's first-impact
analysis. For compression-only the first release time is
`(pi+2*atan(g/(omega*v0)))/omega` and speed −v0.
Unforced normal flight `x=-v0*t+.5*g*t²` ends after `2*v0/g`;
no tensile reaction is allowed. The oracle resolves the impact/flight
times analytically; native RK4 uses a uniform 20-us grid (10-us for
two refinement cases) with no explicit event splitting. Native
zero crossings use local linear interpolation and carry discretization
error. Bilateral "recontact" count in JSON means positive normal
coordinate zero crossings of the attached spring, not physical impacts.
Total energy is physical generalized kinetic minus gravity work plus
the corresponding bilateral/unilateral spring energy. Signed impulse
balance is checked by trapezoidal sum against native endpoint normal
momentum, not a separate hardware measurement.

## Actual conditional evidence

20 cases, 275000 native RK4 steps. At m_l=3 kg, I=.01 kg m²:
m_e=3.969697 kg, Eq.13 peak 2031.733109 N; first native peak
2031.714511 N (20 us) and 2031.732623 N (10 us), same for both
contact laws up to first lift-off. Bilateral minimum force −1953.85 N,
negative reaction impulse 153.90 N·s over 250 ms. The unilateral
first release is 6.337216 ms and recontact analytic 210.210814 ms,
native 210.211091 ms (20 us) and 210.210853 ms (10 us).
Unilateral minimum reaction and negative impulse are zero.
Across nine parameter points, attached spring minima span −4028.22
to −628.30 N, negative impulse 49.84–297.17 N·s. First-force
peak sample error <=.01860 N. Native generalized vs independent
scalar oracle maximum force error .99730 N across all cases
(bilateral-only max .002073 N), max compression difference 1.043 um,
normal speed difference 1.578 mm/s. At center the nonsmooth contact
force error falls .27754 to .03926 N at finer 10-us grid.
Maximum total energy discrepancy 2.301e-5 J, signed impulse balance
error 7.694e-5 N·s; maximum unilateral recontact time error .997 us.
Algebraic effective mass difference <=3.56e-15 kg, compiled frequency
difference <=5.69e-14 rad/s. Numerical errors retained, not author
specific force sensor or waveform agreement. Repeated bouncing occurs
only because the new ideal spring has no damping; cannot claim a real
leg's bounce cadence or actual controller behavior.

Reproduce with authorized exact author proof:
```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_wensing_unilateral \
  --source-pdf "$OEAL_WENSING_PDF" --out wensing-unilateral.json
OEAL_WENSING_PDF="$OEAL_WENSING_PDF" PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 \
  python -m unittest discover -s tests -p test_classic_wensing_unilateral.py -v
```

Full original force-control experiments, damping/contact geometry,
fixture/force sensor transfer, articulated model/operating records, and
independent hardware validation remain unavailable. No original author
hardware acceptance, Fig.13–15 gait-force reproduction, or author
error conclusion.
