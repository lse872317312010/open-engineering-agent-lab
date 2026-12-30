# Xiang, Chen & Jiang (2025): dual encoder speed evidence and serial-clock boundary

Civilian collaborative robot joint, Appl. Sci. 15(5), 2548,
DOI 10.3390/app15052548. Exact publisher version, 27 February 2025, 19 pages,
4,471,704 bytes, SHA-256
`2799b27617e29d88c50a7c86d107fc6dc8b44cbe13f1149e2d521cc7d8af0d10`.
[Publisher PDF](https://mdpi-res.com/d_attachment/applsci/applsci-15-02548/article_deploy/applsci-15-02548.pdf).
Local operator source only; no PDF, plot pixels or waveform records are distributed.

## Replay

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_xiang_dual_encoder \
  --pdf /absolute/path/to/source.pdf --output /absolute/path/to/result.json
PYTHONPATH=src:. OEAL_XIANG_DUAL_PDF=/absolute/path/to/source.pdf \
  python -m unittest discover -s tests -p test_frontier_xiang_dual_encoder.py
```

PDF digest checked before Poppler 240dpi rasterization. Optional Pillow is only
imported by the actual source audit. The native clock and wrong-source tests also
run without Pillow/SciPy. Fig11 p.15 color labeling reverses: reducer red/motor blue
in panel (a), reducer blue/motor red in panel (b). Only visibly supported colored
columns in the shared interior axis window are used (approximately source
800–1200 5ms ticks, clipping 8 pixels per side). Pixel midpoints summarize
displayed ink, not original samples; no filling of occlusions. Error is relative
to the source 500rpm steady target, not standard deviation around a fitted mean.
Graphical uncertainty uses adjacent ±2px columns, ±1.5px vertical padding and
independent ±1px y-axis anchors; it is neither a statistical interval nor certified
full-record coverage. 500rpm may be a reflected speed; the actual ratio is not
in Table 1 and no actual physical output speed is reconstructed.

Reducer midpoint RMS 2.11800 → 1.10122rpm (48.0067% decrease); motor 0.92683 →
1.01311rpm. Reducer graphical RMS boxes [0.70012, 3.94122] /
[0.11806, 2.70850]rpm. Independent worst-box decrease [−286.8622%, 97.0045%]
crosses zero; midpoint trend is supported as visual description only.
Visible peak midpoint 4.84914 → 3.66379rpm; dual graph box upper5.06466rpm,
so this raster cannot certify the stronger ±4rpm statement. Neither this nor
the wrong-color comparison establishes an author error.

## Native mechanical / clock diagnostic

Eqs7–9 and Table1 place both inertias in one elastic coordinate:
J1=2.46e-4, J2=1.15e-3 kg·m², Ks=394Nm/rad. Conditional native
ratio-one equivalent model, no actual reducer ratio assumed. Table 1 lists Kt=100
with unit column 0, and section8 gains differ in notation from the time-constant
definitions of Eqs2–3. The complete closed-loop gain/torque normalization, units,
load motion, filtering and actuator saturation are not independently identified.
Do not substitute an assumed physical torque constant.

Free undamped source mechanical mode f=221.918996Hz, antiresonance93.157821Hz,
unit relative speed and zero common momentum. 1000 native RK4 steps at100µs and
2000 at50µs vs independent sine/cosine reference; maximum absolute numeric state
coordinate error (angles rad and speeds rad/s, not a combined dimensional norm)
3.54856e-4 then2.21722e-5. An inertia-weighted simultaneous speed combination
cancels the isolated free mode; this is a conditional reference, not the paper's
tuned 0.7/0.3 blend. A hypothetical 12.8µs timestamp offset leaves
0.0025908404rad/s maximum residual per 1rad/s relative excitation; at 3.2µs,
0.0006477182rad/s. Exact envelope independently derived from cosine difference.
Serial frame duration does not establish physical sample/latch offset.
Reported 2.5MHz and 12.8µs imply32 clock periods; serial two-frame arithmetic
25.6µs, 74.4µs nominal remainder of100µs; at10MHz, 6.4 and93.6µs.
Remainder excludes nonserial conversion, transfer, computation and PWM latch.
No original hardware, raw traces, author scientific result or complete source
closed loop is certified.
