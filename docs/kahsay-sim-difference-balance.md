# Kahsay fixed24 original simulation difference port balance

Source DOI 10.3390/en18081914, exact 24-page PDF SHA256
26914bffd78daa5ec7837e430ae8458cb72184c2aea5be4de000261f25fc17a2.
This is distinct from the Fig.12 experimental display audit and synthetic
PMSM closed-loop lane; neither is replaced.

```sh
PYTHONPATH=src:. python -m benchmarks.kahsay_sim_difference_balance --pdf /authorized/source.pdf --output /local/result.json
OEAL_KAHSAY_PDF=/authorized/source.pdf PYTHONPATH=src:. python -m unittest discover -s tests -p test_kahsay_sim_difference_balance.py
```

Requires NumPy, local Poppler pdfimages and optional Pillow for source run.
Source original simulation difference plots Fig.9(e,f), Fig.10(e,f) from
pages16/17, not independent hardware. Based on Eq.1 and Table6, if differences
are consistently signed between two solutions with identical load
input, and plotted shaft torque represents physical torque:

* Δω1' = (Δme − Δms)/T1
* Δω2' = Δms/T2
* Δms' = (Δω1 − Δω2)/Tc

Both consistently reversed global signs obey the same identities.
Use source T1=.203, Tc=.0026, nominal T2=.285 and triple .855s.
Read blue and red traces in two short predeclared windows, 0.025–0.095 and
1.52–1.65s, before plot labels in each color's trace vicinity. Black not
evaluated because labels, axes and curve cannot be distinguished by color
mask. Use 101 time columns/window, each with ±2px horizontal and vertical
ink padding; axis y tick/zero tolerance ±1px. Plot x calibration fixed to
visible axis endpoints; local horizontal padding is graphical only, not
clock calibration. Max/min local colored stroke pixels retained; no line
identity outside these windows, no interpolation over missing columns.
Integration is finite quadrature of source display intervals, not a bound on
unseen high-frequency dynamics or raw samples. Conditions with missing
columns are marked unreadable.

All four windows have 101/101 ink support for all four channels. Conditional
source interval balance overlaps in all 12 equation-window comparisons.
Reverse **only the shaft port sign in load equation** rejects 3/4 (does not
reject common reversal of all four difference channels). Substituting the
other inertia value still overlaps 4/4: graph boxes cannot identify T2.
Native OEAL ideal joint RHS at 404 source-display midpoint snapshots checks
independent normalized algebra (max 1.78e−15), and numerical integration
comparison max 1.67e−16. This is not an evolving simulation trajectory: it
checks the source difference ports and native plant RHS at prescribed
snapshots, not an inferred input controller or exact original estimator.
Do not claim independent shaft sensor validation, exact waveform, or
scientific/hardware acceptance; source plotted shaft torque status remains
conditional.
