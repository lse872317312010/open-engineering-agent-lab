# LuGre 1995 original Fig4 varying break-away force

Exact original authorized PDF SHA f9916aa030348ae2eb2a42b29b05b179f9a89a8eda47881f7ef26136fe5cfc7a.
Source p422 Fig4 is the author's simulation of a unit mass under force ramps,
not measured device data. Original Table I friction law reused from existing LuGre
components. The source describes choosing the break-away force when a sharp velocity
increase is observed, without a quantitative detection threshold; microscopic velocity
exists before slip.

Read 12 distinct markers in source 150dpi p422 crop (x75:525,y475:838), doubled
view coordinates. Use affine calibration from the tilted axes anchors
(0N/s,.9N),(50N/s,.9N),(0N/s,1.5N). Three crowded near-axis markers excluded, not guessed.
Approximate display intervals ±.3N/s and ±.012N. Simulate marker-center rates (source
rate boxes not propagated), unit mass zero initial v,z (unknown original initialization),
F_applied=rate*t and stop at first v≥3vs. Compare sampled maximum friction before stop
with friction at first crossings .1,.5,1,2vs, linearly interpolated between native grid
points. This is a conditional detector-choice comparison, not a reconstruction of
the author's criterion or exact continuous force maximum.

Native RK4 at 100µs and 50µs; independent DOP853 in scaled bristle state, reference
maximum on corresponding grid, and existing compiled held-velocity force output
at each fine-grid peak. The near-peak detector agrees with selected source display boxes,
whereas fixed velocity thresholds differ, including early crossings due microscopic
motion. Do not generalize to all ramp rates, dwell-time behavior, source experimental
measurements or independent hardware. The source detector remains unspecified.
No full scientific or hardware acceptance.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_lugre_breakaway \
 --source-pdf "$OEAL_LUGRE_PDF" --out lugre-breakaway.json
```
