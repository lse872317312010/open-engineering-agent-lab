# Liu CTA Test3 archived original-condition comparison, no integration replay

DOI10.3390/en17122974. Restore authorized three private archives:
Track-E ZIP SHA d9350feebc11d9a197aa404a72fc9d0d7c4f9006d361433a12e8288436abcc96
(83,049,801B); source wrapper SHA cb8982487b06e604e4926b0ad479fa68393538f86dea460b061343ad0ae6c925,
exact CC BY VOR source.pdf SHA f012e54bd0bfa442a9ab14e9d763180f1430d5ed633da275f14b12cc99b67064;
Test2–4 display wrapper SHA 6b875d18927a72c8db5856aa39a8b4ccb398825e4c898d5e1d5fdf17159248be,
result57a720b1… and receipt f766ef0b… exact. No source fetch or
new graph extraction. Do not execute old code or export raw traces.

The archived Track-E base 2afcdca… includes 22 averaged full histories
and 12 ideal switched histories plus gate streams. This audit selects
all six Test3 averaged branches and three switched primary branches.
Each recorded 3.8M ticks, zero initialization, 5µs update and 0–19 s.
Source nominal R=1.5Ω Ld=Lq=.05H PM=.314Wb two pole pairs J=.003kgm²
B=.0009Nms/rad then Test3 multipliers J1.5, ψ.9, B2. Reference five-second
edge spacing and alternate literal five-second-period retained, load
3→.5Nm@13s, 300V/500Hz current PI. Averaged old sample held stationary
vs switched ideal centered gate duty latched every20 ticks/100µs.
Actual source PWM, gain implementation and raw sample series not identified.
Primary standard/modified Eq8 use measured iq; Fig2 command and literal
period branches separately marked alternate.

Exact source/read-only record identity: every wrapper size and SHA,
ledger object canonical SHA, raw retained stream and settings digests,
source transcription, old runner, switched packer, parent averaged
reference and receipt. CSV bytes linked to manifest and receipt's CSV
and trace hashes; every selected CSV row numerically identical to ledger.
No raw row data emitted. Full sample/gate digests are recorded by original
execution and **not recomputed**. Actual retained-sample check uses
independent reference convolution, signed-root CTA, disturbance, PI
demand/old-state updates, observer Euler memory and load/sample epochs.
Peak and first retained post-last-excursion next tick witness agree with
stored values; sparse samples cannot certify omitted extrema or settling.

For adjacent retained 5µs pairs use trapezoid stationary flux and shaft
momentum/angle balances (not reintegration or exact solver verification).
Averaged 6×1193 rows with240 adjacent pairs each; switched3×2169 rows,
1215 adjacent pairs each, of which1214 complete gate-covered voltage
intervals; the other one per switched branch is not silently filled.
All 7038 retained gate rows/branch independently reconstruct the bit
voltage; 1006 complete saved carrier means per branch (not all190k).
Gate overlap rejected, actual clipped duration integrated in each retained
interval. Max algebraic reference/command/memory residual <2.1e−12
in respective units; average trapezoid flux<7.4e−8V,
momentum<4.3e−8Nm, angle rate<3.9e−7rad/s. Switched trapezoid flux
<.00375V, momentum<.001836Nm, angle rate<1.403e−6rad/s due finite approximation
across switching edges; exact per-edge continuous current integral unknown.
Carrier voltage averages <1.102e−8V, not a validation of actual PWM.

Compare archived numerical source Table6 peak/settling rounding ±.005
and prior exact display two apertures .35/.60pt with full display suffix
13–19s (matches local preedge interval in Test3). Primary six peaks miss
printed rounding; four settles meet it. Narrow peak one average standard
only, wide peaks four (CTA/std both models); modified both miss even wide.
CTA/std settling both within both display guards, modified both earlier
than wider .57105–.71620s. Preserve absolute observed current magnitude
>4A ticks (nameplate RMS/peak convention unspecified). Do not infer author
error, full publication numeric acceptance, independent hardware or global
controller conformance. Prior alternate branches remain, not competing
source acceptance selections. No model replay, new physical step or fit.

Private operator stdout only:

PYTHONPATH=src:. python -m benchmarks.liu_test3_archived_receipt --track /absolute/Track-E.zip --source /absolute/source-wrapper.zip --display /absolute/display-wrapper.zip
