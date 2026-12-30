# Wang 2DOF RST Fig. 14/15 biased parameter design

[DOI 10.1631/FITEE.1601390](https://doi.org/10.1631/FITEE.1601390),
Front. Inf. Technol. Electron Eng. 2018, 19(4):569–581.
Exact publicly indexed publisher PDF 13 pages, 1,354,191 bytes, SHA256
97f9ca78d5d95c9e1ee64526e54309ff38692aee67ffd62f8e47462ac304e41d.
Local source only; redistribution rights not asserted. Publisher direct
PDF https://jf2.hep.com.cn/36cc1c819ea74a9a8c08d1b697a50b1b.pdf.
Source Table1 R=.171Ω, L=3.521mH, psi=.0913 Wb, Ts100us. Section5
two designs p1=.5464, source 500Hz target, 12000rpm/200Hz fixed speed.
Current sequence 0→6→12→6→0A, Fig14/15 10ms/div and raster-read steps
approximately 10,35,60,85ms in 100ms window. Source Section5.2 explicitly
sets controller Rhat to .7× and Lhat to 1.3×, not altering actual plant.
Source experimental bus, measurement noise/offset, applied voltage,
real switching, raw samples and prehistory not supplied.

Previous OEAL Wang RST compiled model, Fig8 saturation feedback and
impulse sensitivity use nominal parameter designs. Here reuse original
IR expressions and native advance_electrical with independent coefficient
matching Eq18 for biased source design. Eq11 feedforward recomputed with
the same biased estimated R,L, known source flux and speed; one sample
stationary-voltage delay. For a presumed steady source baseline, initialize
controller voltage memory to true-minus-estimated FF; alternate explicit
zero-memory negative keeps known initial reference zero but cannot claim
the source prehistory. Fig8 Eq21 recall modulated voltage after FF removed,
checked by independent D,N factorization. Conditional 360V bus from
existing engineering fixture, also 235V biased sensitivity. No source
DC-link inference. Native and independent affine hold and separate full
rational transfer with actual plant/biased controller compared for
unclipped equilibrium cases only. The matched reduced transfer is a
negative comparator under mismatch, not the source true response.

Eight branches each 1000 periods; actual local flow residual <1.7e−10A,
global accumulated model gap <1.4e−9A, independent Fig8 recurrence <3e−14V.
360V source-conditioned nominal and biased cases unclipped. Bias gives
max |id| design1 ~.08066A vs design2 ~1.52882A; matched reference transfer
negative errors 1.04/1.55A, actual full transfer parity <5.6e−10A.
235V biased design1/2 clip24/21 periods; no rational-linear claim when
saturated. Zero-memory branch likewise does not receive the equilibrium
rational comparison. Source Table2 experimental peak-to-peak id (2.39,
1.87A at 200Hz for the two designs) includes visible ripple and unspecified
window; noise-free native full sample p-p is NOT this measured statistic.

Exact PDF page11 Fig14(b,c)/15(a,b) rendered at 300dpi. Blue median ink
center differences relative to 2–7ms displayed baseline, q windows
15–25,25–32,40–55ms using source 12A scale arrows. Cyan visible extent at
15–30 and40–55ms from separate source 24A arrows. Thresholds20/30/45 and
window shifts ±2px; 85% column coverage. Primary ±3px per endpoint
and scale, wider ±5px sensitivity retained; not source raw waveform or
precise calibration. The nominal/biased 2DOF2 early q delta is visibly
lower than this noise-free native model; conditional comparison fails in
some windows even widened. Both phase-current 12A plateau pp broadly
match all four. Figure colors/marker calibration and source acquisition
channels not known; no author fault inferred. No fitting or source
curve invention.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.wang_rst_fig15 \
  --source-pdf /authorized/paper.pdf --out /private/fresh-directory
OEAL_WANG_RST_PDF=/authorized/paper.pdf PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_wang_rst_fig15.py
```

Normal NumPy; optional Pillow/Poppler for exact PDF display aperture.
No external fetch at runtime or original source redistribution.
Source exact PDF and native/component pins verified. No original numerical
reproduction, scientific acceptance or independent hardware acceptance.
