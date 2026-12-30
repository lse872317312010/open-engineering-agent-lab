# OpenBLDCData PG observation limits: source notebook, synthetic only

Dataset/documentation: Robertas Ūselis, Open BLDC Motor Test-Bench Dataset
for Vibration and Current Analysis (2026), https://github.com/Atikas/OpenBLDCData,
CC BY 4.0. This independent diagnostic is modified analysis, not the author's
notebook or measurements. No new paper identity.

Exact commit 7fc10ff89a80528f9084145ec8ba7052defe2fdf:
https://github.com/Atikas/OpenBLDCData/blob/7fc10ff89a80528f9084145ec8ba7052defe2fdf/src/RPM_calculation.ipynb.
Actual notebook bytes 83,161 SHA256
0c9a3ec68015d5236435ce65bb61af15e0fc9a56c82076fea24d29719a826272,
plus exact README and license checked. Local Git blob hash computed in
addition to SHA and size; not an independent remote Git tree attestation.
Canonical notebook CSV data/analize_healthy10_1000rpm_64mA_bat.csv at that
commit returned HTTP 404 from exact GitHub contents and raw public
endpoints. No substitute source, no raw recording, no raw-data replay.
The original notebook was parsed statically (saved text outputs only).

Source notebook: 531,304 rows and displayed duration 531.30 s; 53,348
rising pulses, six rising pulses per full revolution, 53,342 overlapping
six-edge intervals. Saved mean 1004.1 rpm, population standard deviation
7.3 rpm, min/max 999.4/1017.6 rpm. Each estimate is assigned the ending
edge time. Not fresh measurement evidence.

Independent purely synthetic constant 1004.1 rpm, six equally spaced
rises/revolution, first observation on ideal 1ms ceiling grid.
True edge spacing 9.959167 ms, revolution interval 59.755004 ms; estimate
updates about100.41 Hz but integrates a preceding ~59.76 ms interval
with midpoint ~29.88 ms older than ending timestamp. Consecutive six-edge
windows overlap by five intervals; sample count is not count of independent
revolutions. On phase zero, 53,348 pulses yield 51,169 10ms plus 2,178 9ms
edge intervals, 40,274 60ms plus 13,068 59ms revolution periods. Six-edge
estimated mean 1004.152291 rpm and population SD 7.289465 rpm, min/max
1000/1016.949153 rpm, with perfectly constant true speed. Three additional
phases agree closely; saved source spread is compatible with quantization
but original extrema lie outside the ideal grid, so cannot attribute all
real variation to it. Independent analytical phase-distribution check,
per-revolution uncertainty bracket and conditional long-span count bounds
assume no lost edges, exactly constant speed and calibrated ideal clock.
They are not bounds on actual source hardware.

For two independent uniform timestamp quantization errors of width 1ms,
their difference has SD 1ms/sqrt(6), giving about6.86rpm under linearized
sensitivity. The notebook uses a 1ms/sqrt(2) approximation; at exactly
1004.1rpm this produces about11.88rpm. Deterministic same-grid samples
are correlated rather than independent uniform endpoints. Neither
statistical assumption establishes true mechanical speed ripple.

README identifies healthy10 firmware v1 timer tick timestamps and
upstream INA226 DC current (2mΩ), not actual synchronized phase current,
shaft torque or absolute signed rotor angle. PG output is from driver,
not calibrated raw encoder epoch; unknown actual voltage/current samples,
clock calibration, read ordering, missed edges, jitter and direction.
Do not infer a signed speed or independent hardware performance.
Scientific/hardware acceptance remain unassessed; paper increment zero.

Replay with exact operator-local notebook, README and LICENSE:

    python -m benchmarks.openbldc_pg_quantization --source-root /absolute/source --out result.json
    python -m benchmarks.openbldc_pg_quantization --source-root /absolute/source --out result.json --verify-only

No source files are bundled or redistributed.
