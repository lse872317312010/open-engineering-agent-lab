# Kang/Choi SVS ideal dynamic replay, existing DOI 10.3390/en19153621

Exact 29-page publisher CC BY VOR (SHA a1653c3dc0725ae407c5a734a7e9ea802f82c50f4faabfbec283cea3005f8b19),
1,684,569 bytes; exact author companion ZIP (SHA e8f4c690580e56852853f30058b84d44bfa46f52d1e737478cb307c56917192d),
15,095 bytes. `make_svs_figures_5_7.m` SHA 1513a28d296a33dcbc6c6e34e23bbd682e4a44bc4af177cfc0f1e0158daf58e4.
No external script is executed or bundled. Exact source documents remain operator-local. Generic strict PDF source ingestion refuses control glyphs
(19 on pages 6, 7, 9, 10, 11); extracted UTF8 SHA d02deb437c89f6809d0febdf3e8ae4e67b9b46ee8f99bc06e011efd798378841,
86,062 bytes. Do not remove glyphs or override strict intake. This separately reviewed numerical transcription of Eq48 and the supplied dynamic script
(which names the earlier reference's Eq58) supplements the existing static compiler witness.

Author ideal no-noise conditions: 300→500 electrical rad/s @1.5 Nm,
500 electrical rad/s 1.5→4 Nm load, fixed 500 rad/s 1.5→4 Nm torque,
375 rad/s/4.5 Nm with 12% voltage sag 50–170 ms. Model A 4 poles (2 pole pairs),
R=1.1Ω, Ld=.059H, Lq=.101H, flux=.193Wb, J=.00042 kg m², B=.0001 Nm s/rad,
6A and 196.7V. Sample 100µs, RK4, speed natural frequency100rad/s ζ1.2,
current bandwidth1500rad/s; source gains, speed/backcalculation and current
antiwindup fixed. Source torque reserve .98, numeric reference margin .995,
601-point projection/torque envelope, quantized caching .1rad/s/.01V (positive
MATLAB rounding convention). Conventional min-current grid, speed and SVS
anchor reference reuse prior known formulas. Native physical equations and
independent source-rounded derivative run all 12 ideal method/condition
problems separately. At each same old state/issued dq voltage/load, compare
one rounded and one native RK4 step, not a common full-trajectory equality.
Use actual native PMSM state derivative; mechanical speed is electrical /2.
No claimed SVPWM switching, deadtime or physical test; applied ideal average
dq voltage, and fixed-speed test explicitly clamps speed after integration.

Metric timestamp follows the actual source script: post-RK4 state stored
under pre-step time, inclusive endpoint executes another update. Output
count is therefore source-labelled updates, not ordinary duration/period.
First in-band continuous sample run (20 ms speed/load; 10 ms torque),
source 10–90 torque interpolation and pre/final mean, saturation ratio
<.999999 as source code, sag window [50,170) ms. Sparse outputs are derived
simulation aggregates, not raw author waveforms. Source Table9/10 ideal
54 reported quantities: 53/54 source-rounded reproduce displayed precision
or printed inequality (SVS sag maximum .0024525 rad/s vs .003); native
44/54. Conventional load saturation 160.5ms native vs159.5 source,
conventional torque rise18.7936ms vs18.82, sag RMS4.7670 vs4.796. Differences
are retained, not interpreted as author errors. SVS load recovery70.5ms,
max deviation40.5151 vs40.52; source conventional114.9ms,56.02.
Ideal sag native speed-only 0 and SVS .000763 rad/s RMS; higher SVS current.
Two explicitly conditional ideal negative tests: estimated Vm +5% and
controller Lq −10%, actual plant and PI gains unchanged. Lq negative increases
RMS sag speed deviation to .540925 rad/s and 0.9ms saturation; it does not
reproduce the author's *nonideal* Table11. Missing fixed PCG64 noise CSV
and all raw author CSVs make original nonideal Tables10/11 unavailable.
No fabricated random sequence or author hardware claim.

```sh
PYTHONPATH=src:. python -m benchmarks.kang_svs_dynamic \
 --source-root /operator/authorized/source --output /operator/new/result.json
```
