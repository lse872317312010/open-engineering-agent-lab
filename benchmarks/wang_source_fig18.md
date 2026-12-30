# Wang original Fig. 18 switch-display timing diagnostic

Requires exact authorized 18-page CC BY 4.0 publisher PDF
[Wang et al.](https://www.mdpi.com/2032-6653/14/3/64),
DOI 10.3390/wevj14030064. Source and render raster identities are checked
or recorded; no PDF or raster is distributed. Local NumPy, Pillow and
Poppler pdftoppm are required for the optional source benchmark.

```sh
PYTHONPATH=src:. python -m benchmarks.wang_source_fig18 \
    --source-pdf /authorized/source.pdf --out /local/fresh-output
PYTHONPATH=src:. python -m benchmarks.wang_source_fig18 \
    --source-pdf /authorized/source.pdf --out /local/fresh-output --verify-only
```

Fig. 18 page 16 shows the improved-modulation switch-state and current
capture at 13,000 rpm. The lower-left display has three vertically
offset traces. Their display colors identify them, not confirmed
phase assignment or electrical polarity. Independent 150/300 dpi
renders of the same source and three thresholds per trace yield a
visible 4/0/2 transition count. The continuously readable teal
trace has one display level inside the crop, while two black pulses
and one red pulse are discernible. Unknown pixels and transition
brackets are retained, not interpolated into claimed raw timing.
The existing OEAL edge counter agrees on the six ordered observed
transitions using a representative normalized event sequence; no
plant, modulation, or switching-loss simulation is admitted.

All edge brackets include ±2 base-pixel axis endpoint and transition
uncertainty. The black pulse-width ratio is derived without choosing a
physical clock. The source header reads 5,001 data points and 800 ns
sample interval. If a uniform contiguous record, 4 ms aperture matches
the 400 us/div top scale across ten divisions. The lower zoom is
20 us/div or 200 us across ten divisions, matching the nominal
5 kHz carrier period, but printed bottom endpoint labels differ
by 10 ms. Consequently, the local 200 us timing conversion is
conditional only; actual zoom timebase is not established.
No exact ADC/PWM epoch, gate polarity, pulse count outside the scan,
hidden narrower switching events, energy/loss or original full
scientific/hardware claim.
