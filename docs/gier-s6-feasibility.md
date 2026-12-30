# Gier fixed24: companion S6 MTPC/FW lookup compatibility

Existing target DOI10.3390/en17236096, exact target PDF 3,863,038 bytes
SHA256 4b31229e5f03aeffc8551ce7b7360a96d178d5d27f0b487a94e32a8aed7e2763.
Already-bound companion [Energies 17(19),4796](https://www.mdpi.com/1996-1073/17/19/4796),
DOI10.3390/en17194796, official online open-access source (25 September
2024) §2.3,3.2,3.3 Eq2/Eq5/Eq6/Fig11, Supplementary Materials. Exact
companion article PDF binary not acquired in this gate; original local
official supplement ZIP from publication (9,556,860 bytes)
SHA256 d1d1df8c2da700e2536567fbd2ea1d05bb8bba72e7dead7308c66ad37589b35a;
S5 299216 bytes SHA cced6502d091bf78ba86174d52239891008760cd7d9ebd1632a96f3a7c0ac588,
S6 200442 bytes SHA 789838fff35b5c2c9881d8146702db466fa6339535930f7381636396ab54cfa8.
S6 is actual author **lossless model optimal-reference table**, not measurement,
not new catalog identity. S7–S9 are separate lossy model data, unused.
Prior Q1–4 2084 measurements and Fig16 dynamic loop / S5 differential
checks unchanged; no raw source tables redistributed.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.gier_s6_feasibility \
 --pdf /absolute/target.pdf --companion /absolute/original.zip --output /absolute/fresh.json
PYTHONPATH=src:. OEAL_GIER_S6_PDF=/absolute/target.pdf OEAL_GIER_S6_FEM=/absolute/original.zip \
 python -m unittest discover -s tests -p test_gier_s6_feasibility.py
```

Original S6 Id/Iq tables: 171 speeds 0:100:17000 mechanical rpm, 88
torque labels 0:2:172 and 173.4Nm; TrqMax 171 rows. All 15048 paired
conditions inspected. Two source NaN pairs 5900rpm/122Nm and
6100rpm/116Nm refused; no imputation. 15046 valid within S5 interpolation
domain; no extrapolation. Source high-label columns often repeat max
torque pair: comparison to min(label,Tmax) is a declared conditional
clamped-label interpretation, not recovered author MATLAB indexing.
6784 labels above source Tmax; raw-label error max142.642Nm,
clamped-label error max0.326302Nm/RMS0.081918Nm. S5 torque map vs
independent flux torque identity max0.0279693Nm, not independent
physical measurement.

Companion p4, Rph=.0436Ω, phase current **peak** 250A, 600V DC bus;
limits |i|≤250A and phase voltage peak≤600/√3=346.4101615V.
Independent current/voltage/torque identity with S5 bilinear flux
(interpolated from exact map, no clipping), electrical speed =4 times
mechanical angular speed. Compiled existing OEAL dq state derivative
and torque on every valid row. Direct Eq2 T=1.5 p(psi_d iq−psi_q id);
u_d=R id−omega_el psi_q, u_q=R iq+omega_el psi_d (steady dq assumed).
Compiled torque error max1.137e−13Nm and equilibrium derivative
residual9.895e−10A/s, which is not feasibility since impossible voltage
can satisfy algebraic equilibrium. Roundoff tolerance1e−8 for
strict limits; all current feasible, 1129 voltage >limit, 872 >0.1V
above, none >1V. Worst 347.09759V at13700rpm/12Nm. Preserve differences
due to use of bilinear S5 and source optimizer unknown, not author
error. Using mechanical angular speed as electrical hides all1129
strict failures; treating peak values as RMS wrongly overcurrent2218;
using .073Ω target identification paper equivalent resistance rather
than companion phase resistance overlimit9859, sensitivity not source
parameter correction.

S6 maximum torque173.4293566Nm and maximum mechanical power82.19912kW
match companion printed173.4Nm/82.2kW. Characteristic current from S5
q=0 zero-flux linear interpolation97.350023A vs printed97.35A.
Independent full-disk finite-grid **feasible sampled lower bounds**
2A/1A grids at 0/5000/10000/17000rpm. Fine lower bounds
173.331/155.824/58.568/30.570Nm vs author Tmax
173.429/155.881/58.660/30.759Nm. No continuous optimality/upper-bound
claim; S6 input pairs and grid model share same FEM source, not
independent physical evidence. The conditional interpolation model
may differ from authors' continuous optimization.

At worst voltage case apply ideal dq-circle clip to voltage and hold
100µs, explicitly engineering probe (S6 no time domain, no PWM or
author clock). Native existing RK4 two steps (50µs), independent
matrix solve four steps (25µs) with same separately interpolated S5
differential inductance; do not treat as exact derivative of flux map.
Worst-case change [+0.034621,-0.025324]A, difference1.5723e−6A;
zero-speed within-limit control unchanged. No source/controller
reconstruction; source raw dynamic command remains absent.

Exact code/source pins, optional openpyxl only after source pin;
fresh exclusive staged output. Actual3/3; minimal2/1 optional skip.
BLAS1/9 actual byte-identical on reviewed runtime, SHA256
af56f87b46b3cea7e3169f54f9fa3b56e5c53baaa23bc131120d52dae7d9651c.
No author optimizer, full science or hardware acceptance. Private
aggregate contains selected numeric metrics, no full source tables.
