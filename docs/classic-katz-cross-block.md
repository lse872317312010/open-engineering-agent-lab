# Katz historical 8.3: cross-record-block held-out measured-data support

The exact author public repository, commit/tree and source CSV/lookup/script/README pins are
verified with the existing measured thermal benchmark's source contract. The actual original
67,320 CSV rows contain one time reset; blocks 1/2 have 20,256/21,380 unique timestamps.
The historical thesis PDF SHA is retained, not rechecked in this run. Timestamp group means
preserve mean measured products V·I and τω rather than multiplying separately averaged channels.
Flag values are reported as mixed observations only; their meaning is not assumed.

Train-only median of five nearest neighbors (at least 3 within normalized radius strictly below 1)
in the opposite record block. Use declared scales (.1Nm,5rad/s), (.02Nm,1rad/s) and the latter
plus .5V bus. Separate both validation directions, no extrapolation, no held-out power in
training. Report input power, net electrical-to-shaft proxy, and held shaft plus predicted net.
Only compare the existing author lookup on the identical supported in-map subset; that source
map is not independent held-out training. Neighbor count, torque range, voltage differences and
mixed flags quantify limited support; no claim statistical independence of repeated nearby
train samples. The bus-matched strict variant has very few rows, so its error is not representative.

For thermal evidence, use existing OEAL native `thermal` over each contiguous supported original
held-block segment separately, no gaps or cross-block joins, ambient25°C initial condition,
source Rθ1.23K/W Cθ32J/K. Compare predicted and measured-input net power proxy, not measured
temperature. Report summed proxy energy and longest actual segment (both use same times).
Independent brute-force neighbor distances at 25 selected queries plus 4/3 actual sparse queries,
and independent affine-input exact thermal recurrence. Unknown actual temperature, raw source
flag semantics, calibration and physical power dissipation remain open.
No scientific/hardware acceptance.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.classic_katz_cross_block \
 --author-repo "$OEAL_KATZ_AUTHOR_REPO" --out katz-cross-block.json
```
