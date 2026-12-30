# Classic3.2 Liu Fig2 Scheme III rank-deficiency and physical excitation gate

Exact authorized Liu et al. 2011 accepted manuscript DOI
10.1109/TIE.2010.2054055, 2,178,487 bytes, SHA-256
`e339efb216a6a3a749e80cbe289913ddb115b83257989a96976008460ff0d6a5`.
Existing classical identity, preserve Fig5/6 error analysis, Fig7 pulse,
Fig9 series resistor and Fig10 cooling. This is a distinct original Fig2
Scheme III failed parameter estimation, not the proposed pulse method.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_liu_rank_fig2 \
 --pdf /absolute/source.pdf --output /absolute/fresh-result.json
PYTHONPATH=src:. OEAL_LIU_RANK_FIG2_PDF=/absolute/source.pdf \
 python -m unittest discover -s tests -p test_classic_liu_rank_fig2.py
```

Exact PDF, native PMSM state derivative and RK4 pinned; optional
Pillow/Poppler only for actual graph evidence; exclusive staged output,
no overwrite. No source graphic/raw data redistributed.

Source Table I/II nominal R=.373Ω including terminal wire, ψ=.0776Wb,
Lq=Ld=3.24mH, five pole pairs, inertia .8e−5kg·m², rated 400rpm/4A,
36V DC link. Fig2a exact visible data tips: R=.8953Ω at .7166s,
ψ=.06704Wb at .8s, L=.002433H at .7166s. Different timestamps;
paired R/ψ only a **conditional plateau interpretation** backed by
displayed flat late estimates, not synchronized raw observation.
Actual operating speed/current in Fig2 not established.

At id=0 Eq3a and Eq3b give ud=−ωLq·iq, uq=R·iq+ωψ.
Resistance and flux cannot be separated at a fixed iq/ω. For nominal
R/ψ vs the conditionally paired ill-converged Fig2a values,
null ratio Iq/ωe = (.0776−.06704)/(.8953−.373)
= .02021826536 A/(electrical rad/s). Not recovered author iq or
speed; nominal reference is a different source operating context
and Fig2's effective L differs from Table I's nominal L. Do not
assert full voltage equivalence of those literal source states.

Use separate original displays (not independent physical experiment):
* Fig2b two line styles for different estimator gains, t≈.502/.801/
  .900s. Compare difference R_dotted−R_solid and
  ψ_solid−ψ_dotted, predicted by trained null direction,
  **3/3** broad graphical intervals overlap; wrong sign 0/3.
* Fig2c unfiltered drift, t=5/10/15/19s. Original time0 data tips
  R=.373Ω, ψ=.0776Wb. Conditional relation
  ψ=.0776−ratio(R−.373) predicts each late flux box, **4/4**
  overlap, wrong sign 0/4. All four R intervals wholly negative,
  representative centers rejected by existing positive-R physical
  MotorParameters; never integrate these as real PMSM parameters.
  Graph overlap is rank-null direction consistency, not source
  actual excitation identification or authors' complete LMS model.

Actual Fig2 PDF p5, 300dpi crop (100,150)-(1280,1800), reviewed
label/data-tip marker checks. Fig2c ψ x242..605 0..20s, y1059..1242
.15..0Wb; R x239..601, y1320..1531 +4..−4Ω. Fig2b 0..1s
x799..1110; ψ y119..301 .079..076Wb; R actual labeled ticks
y392..568 .45..0.25Ω. Initial draft used upper axis border instead
of .45 tick and was corrected before final computation; original
draft retained only as provenance. Fixed reviewed bands avoid legend
and data tips; source dark ink union ±2 columns and ±3 rows.
Separate plot times are graphical centers with limited aperture,
not measured synchronous points or statistical uncertainty.

Independent source-conditioned native excitation test:
prescribe rotor speed 300rpm (not source); electrical 157.0796rad/s
and compatible iq=3.1758777A. Common effective L=2.433mH for
both R/ψ alternatives isolates q-null direction. Voltage equality
0V and current equality at the equilibrium; compare actual native
electrical state_derivative/RK4 with independent complex solution
i(t)=i_ss+(i0−i_ss)exp[(-R/L−jω)t], i_ss=(u−jωψ)/(R+jωL).
No mechanical dynamics solved (speed fixed by assumption).

* Common voltage +1V q step, initial compatible point, different
  10ms terminal currents: vector difference .934096A.
* Held iq=2A reference voltage from nominal-R/ψ branch produces
  required baseline voltage difference .614161V and terminal
  current difference .631107A.
* Wrong mechanical rather than electrical speed in null ratio:
  baseline voltage difference 1.327009V and terminal difference
  1.363625A. Conditional at rated400rpm the null ratio implies
  iq4.2345A; source nameplate4A is not necessarily identical dq
  amplitude convention, so no rated-feasibility inference.
* Use literal nominal 3.24mH instead of common 2.433mH:
  d-voltage requirement differs −.402585V even at compatible q
  point; therefore cannot equate full literal parameter tuples.

Two native RK4 integration grids 40/20us, .01s each, 9 cases
(8 positive R/ψ branches + literal-L negative), 6,750 total
native steps; max fine independent error 1.875e−11A. These
integration steps are not original 83.3us estimator update clock.
No original LMS gains, filter/initial state, measured current,
speed, voltage, saturation or raw records supplied. Not full
original experiment, scientific or hardware acceptance.

Complete actual CLI runs with initial OPENBLAS_NUM_THREADS=1 and 9
matched SHA-256
`c134741ff0e68e88e25620f981de7a2f519fbfffebe11a583fc8024e646dad5f`
on reviewed runtime; no cross-platform byte guarantee.
