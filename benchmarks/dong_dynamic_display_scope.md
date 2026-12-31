# Dong: Fig13/14 dynamic display and Fig15 timing/branch scope

Existing fixed24 DOI10.3390/en17010147 CC BY4.0 exact VOR PDF 8,259,636B
SHA be703cddd893f64c83d1b7ec5b84a31581aa7a48afa1b02e9285f8c10cc4ee40.
New Fig13/14/15 embedded JPEG bytes pinned; no image or pixel series
distributed. Existing dong_source_harmonics audited Fig6/11/12;
ab8_dong_rotating_switching previously tested steady fixed-speed
segmented holds. This diagnostic is separate and does not rerun them.

## Source display and clock
Fig13 source speed reference 2000→2500rpm, text <0.1s tracking.
Exact display labels speed1000rpm/div, Te5Nm/div,time100ms/div;
Fig14 10→8Nm *load* prose, displayed Te10Nm/div, speed1000rpm/div,
time50ms/div. Label readback from exact embedded image (OCR/manual
registration checks); internal axes measured over ten horizontal/eight
vertical divisions, edge ±2px; actual instrument calibration unknown.
Magenta speed and cyan torque, three dominance thresholds25/40/60;
pre-selected columns150–799 and1350–1649, trace-specific row masks,
source labels/other channels excluded; ±3px trace bounds. No
interpolation over missing columns. Support envelope is visible ink,
not raw extrema, instrument error, statistical CI, or synchronized data.

Fig13 before-after speed center496.6–505.7rpm, broad union
[359.55,662.13]rpm includes500. Median-reference visible 10–90 crossing
intervals union3.59–24.07ms using first supported crossing and ±3px
aperture, not command-to-reference settling time. Broad pre/post
ink can meet 10% threshold at scan start; left-censored, cannot assert
an unconditional rise bound. Source no exact command timing or
definition of <0.1s; actual author speed loop unavailable.
Torque center+1.219Nm, broad[-.544,2.857]Nm, transient visible
rise relative pre envelope about4.809–6.667Nm; not actual load.
Fig14 measured-ink Te center−1.347Nm, broad[-2.976,+.451]Nm
includes written −2Nm load but is not independent measured load;
speed center0rpm, broad[-135.29,+135.29]rpm, whole visible span
143.66–161.62rpm. No raw load/torque calibration or actual steady speed.

Fig15 reported CQCD/IQCD/LCDV15.7/21.8/15.3µs. Exact color bar endpoints
relative to zero tick intervals [15.653,15.790], [21.642,21.800],
[15.157,15.293]µs all overlap printed rounding±.05µs. Using actual
colored width instead, CQCD [15.837,16.060] misses its rounded label;
origin/width distinction explicit, no author error. Reciprocals
63.69/45.87/65.36kHz are nominal compute-time arithmetic, not source
sample rates or hard real-time guarantees. Table4 first counts6/6/3,
second0/6/3; §6.3 repeats CQCD label for the second method and states
three second-vector comparisons vs Table4 IQCD six. Preserve ambiguity.
Actual PWM/ADC/MCU timing and other compute overhead unknown.

## Source dynamic branch only, conditional first-word native counterexample
§4.1 Steps2–3 use Δωr>1 or old zero→full first vector whole period,
Δωr<1 and old nonzero→three candidate first vectors then second
selection. Exactly1 with nonzero old has no stated branch. The meaning
of speed error magnitude is unspecified; source positive +500rpm =
+52.3599rad/s selects full either way, conditional negative reverse
with same magnitude selects three under literal sign, full under
absolute value. Not source negative-speed experiment.

Use prior simulation Table2 R=.15Ω L=1.625mH p4, conditional
300V DC and 18Apeak or 18Arms inferred flux (not actual experiment
DC/flux), speed2000rpm and 50µs hypothetical period, initial d0/q
torque10Nm equivalent and same target (not known Fig13 load);
theta=0, six possible previous active words. Compare source Euler
first-vector L1 as previously used. Eight distinct whole-first-word
native holds×8 RK4 substeps compare to exact rotating electrical map;
12 candidate decisions; six local first selections miss global
first cost, max4.195A excess. Example 18Apeak old6 full3/local1,
actual whole-word endpoint reference error3.656/7.362A. This local
whole-first comparator is explicitly NOT the actual dual-vector
second selection; dynamic source first whole hold is correct source
branch scope. No speed state update or mechanical load-port
reconstruction. Native endpoint parity≤8.07e−11A. No original
dynamic load response, full controller or independent hardware claim.

CLI produces only derived JSON stdout:
```sh
PYTHONPATH=src:. python -m benchmarks.dong_dynamic_display_scope --pdf /authorized/source.pdf
OEAL_DONG_DYNAMIC_PDF=/authorized/source.pdf PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_dong_dynamic_display_scope.py -v
```
Optional fitz/Pillow for source image decoding only. No OCR dependency
at runtime or source-image output.
