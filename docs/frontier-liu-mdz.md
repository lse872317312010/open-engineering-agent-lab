# Liu et al. cross-cycle current reconstruction (scoped)

**Source:** Shilong Liu et al., Machines 14(8), 896, 6 Aug 2026,
[A Cross-Cycle Dead Zone Compensation Strategy for Phase Current Reconstruction in PMSM Drives](https://www.mdpi.com/2075-1702/14/8/896),
DOI 10.3390/machines14080896.
[Original 21-page PDF](https://mdpi-res.com/machines/machines-14-00896/article_deploy/machines-14-00896.pdf)
SHA-256 595eeae9cb4e108b60e087322e7ae5fde7acfa433f02f0e730d57b3ca298f4bd.
Original publisher PNG assets, not web-previews:
`https://mdpi-res.com/machines/machines-14-00896/article_deploy/html/images/machines-14-00896-g015.png`,
`g018.png`, `g021.png`. Exact byte/decoded pixel hashes in benchmark; retain locally,
no raw source bundled.

Run:
```sh
PYTHONPATH=src:. python -m benchmarks.frontier_liu_mdz --source-dir LOCAL_SOURCE
OEAL_LIU_MDZ_SOURCE_DIR=LOCAL_SOURCE PYTHONPATH=src:. python -m unittest discover -s tests -p test_frontier_liu_mdz.py
```
Local source folder contains `source.pdf`, `fig015.png`, `fig018.png`, `fig021.png`.
Identity checks run before optional Pillow import. Geometry/native stages need no Pillow.

Eq2–11, Table2, Section3.2 and 3.3: per-unit ideal hexagon, source 10kHz PWM,
xblind=.08 implies 6.928203μs minimum active first-half interval; Table3 dead time
2μs and ADC1μs do not specify actual settling/trigger schedule. Nearest measurable
projection via rotation/reflection checked against independent six-triangle distance
search. Native OEAL centered SVPWM duty comparison only in circular linear region,
not hexagon outside circle. Typed IDCS voltage-debt and RACS second-vector recurrence
uses existing OEAL compiler. RACS alternates sampling only for MDZ references.

Source R=.425Ω, Ld=.0078H, Lq=.0105H, flux=.12475Wb, p=5, J=.0009kg·m².
**Synthetic 48V bus**, fixed zero-speed/angle ideal segmented switch projection,
sample at first active midpoint (diagnostic assumption). Table3 200V motor rating is
not actual DC bus. Independent exact RL check. No device dead time/drop, actual ADC,
controller PI gains or hardware data, no original closed-loop claim.

10,086 sector-grid probes (duplicate boundaries included), 4,608 measurable,
nearest-distance residual4.23e-16pu; 7,530 circular region OEAL duty check2.50e-16.
162 periods/2,268 half-segment holds, independent native max2.06e-14A; compiler
recurrence error0. Simultaneous Table2 reconstruction error2.22e-16A;
asynchronous midpoint sample pair used as coincident gives .10234A center-epoch
error despite adequate windows. Feasible RACS pairs balance exact volt-seconds
but current endpoint differs from equal mean-voltage hold up to .0004621A.
At ref [.66,0] the RACS second command [.699521,-.08] lies beyond ideal hexagon;
IDCS next target likewise, both stop with debt intact. At [.35,.10] measurable
reference, both sample every cycle; nominal 4A magnitude exceeded in synthetic
stress, not a deployment test. Rated RMS/peak convention unknown.

Physical Figures15/18 (150/1000rpm), Tables4/5: all sixteen RMS/MAE scalars within
conditional **visible geometry** envelope derived from manually calibrated axes,
blue mask, ±2 columns and ±4 y pixels. Fig15a eight clipped columns; raster
decimation/clipping can hide values, so no raw sample statistical/hardware
reproduction. Fig21 2A reference step: source cursor 0.930/1.138ms, independent
pixel timing .93165/1.13868ms from 800μs/div (tolerance included), labels 2.4/3.3A
imply ~20%/65% overshoot but channel gain not independently calibrated.
Original controller gains, raw data, actual bus, ADC and saturation/tie details
unavailable; source-scoped component/ideal native diagnostic only, scientific
and hardware admission remain blocked.
