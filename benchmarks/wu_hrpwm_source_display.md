# Wu & Wu 2025 HRPWM source display companion

DOI 10.3390/act14040181, original CC BY paper (22 pages,
37,468,741 bytes); strict PDF ingest rejects its size, retained.
Use exact operator-local PDF and 180-dpi PPM pages 11 and 14
from Poppler (pdftoppm -f 11 -l 11 -r 180 paper.pdf raw, then page14).
No original PDF/figures bundled.

    PYTHONPATH=src:. python -m benchmarks.wu_hrpwm_source_display --pdf /local/paper.pdf --pages /local --output /local/new.json

Prior HRPWM serializer/current-loop evidence remains unchanged. This
source display diagnostic measures only original graphic bands and
summaries; no raw waveform reconstruction or new hardware.

Fig11: visible zoom grid 10 divisions at 2 ns/div, 936px total.
Color-band crossing slices identify 16 positive rising/16 negative
falling edges (15 intervals each). Mean spacing 797.009/799.858 ps,
3px guard intervals [783.439,810.753]/[786.270,813.620] ps
include source 800 ps; every adjacent interval also includes 800 ps.
Cursor gap 3.9957 ns, 3px guard [3.843,4.151]ns confirms source 4 ns.
First rise/fall color-band midpoint gap is 4.188 ns; 3px interval
[4.034,4.344] excludes 4ns, but 6px widened guard includes it,
and these are not necessarily the cursor threshold. No claim source
jitter: printed 31.7ps RMS is below 3px guard64.1ps.
16000×800ps=12.8µs, scope78.12451kHz=12.80008µs,
source printed1.28µs retained as arithmetic discrepancy, already
discussed in preceding evidence. Host current telemetry40kSPS is
not a 40kHz current-control or directly observed PWM-rate trace.

Fig15: fit independent separate 5Hz sinusoid plus offset to
centerlines of visible main pre/post strokes, excluding enable edge.
The fitted trends are display-derived, not original controller
commands or raw samples. Main visible detrended peak-to-peak
4.6394/2.2996mA (50.43% reduction); 3px vertical-only intervals
[3.9099,5.3689]/[1.5701,3.0291]mA include reported 4/2mA.
Combined time+vertical fixed-fit uncertainty is wider and overlaps;
not a statistical confidence interval or uncertainty of fitted model.
Using the same main fit in the separately zoomed partial window gives
3.1138/1.3353mA; the 3/6px combined fixed-fit bounds separate those
display spans, but partial windows do not determine the full-condition
maximum. Original raw current logs/metric extraction unavailable.
No actual independent hardware, full original numerical reproduction,
or scientific acceptance.
