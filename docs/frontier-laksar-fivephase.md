# Laksar five-phase optimal-current taxonomy – actual source data and implementation audit

Jan Laksar, Tomáš Komrska, Václav Šmídl, Ondřej Suchý, Zdeněk Frank, Lukáš Adam,
Zdeněk Peroutka, IEEE TIE 73(3)3602–3613, online 5 November 2025,
DOI 10.1109/TIE.2025.3618891. Exact [institutional index](https://dspace.zcu.cz/items/0ddc6223-c7c7-45cc-8b8b-2c3c6962bad1)
and author-uploaded indexed accepted journal text. Exact VOR PDF bytes not
retrieved (publisher 418, institutional 429); do not describe this as PDF-bound.
The [author source repository](https://github.com/AI-RICE/CurrentSetpoints5f)
commit ea34c10b47defc79373761a32e748037a66b691e (October 2 2025) has the
Machine2 parameter and generated MATLAB/C approximation files. No separate
code license found; static numerical/source inspection only, no external
scripts/compilation or redistribution.

[Author original dataset](https://zenodo.org/records/21467737), DOI
10.5281/zenodo.21467737, CC BY 4.0. Numerical_opt_maps.rar full official
MD5 e4a3309afaf89d3df6f3e757ae041f83 recomputed (SHA pinned);
Machine2 member CRC ecb22a89. Waveforms_Points1-8.rar only byte ranges
0–1048575 and 1048576–25165823 retrieved; entire waveform MD5 not computed.
Source RAR5 member Tek000.png CRC50e9b335; Tek000_ch7.mat CRC07ef446a,
Tek000_ch8.mat CRCe80179cf. Exact uncompressed SHA pins, actual MAT v5.
The Ch7/8 measurements are 1.5M × 200 ns scope samples (not current-control
clock). Ch7 scope voltage is biased; physical DAC scale/offset not recovered.
Ch8 is current A. Neither header explicitly maps Tek000 to Fig10/Table V
point, so no claimed original point reproduction or torque inference.
Independent spectral bin and harmonic least-squares refined frequency compare
the actual records. Raw waveform is not redistributed. No physical test run.

Source MATLAB Machine #2 numerical map (ZSC smooth, 850×804) has 616,088 finite
nodes and 67,312 invalid nodes, source 8 represented region labels although
the general taxonomy has 9. Independent torque and transform from source
IPM exact numeric fields (p=8, 5 phases, A=0) verify all finite nodes and
3,791 stratified peak checks on original 700-angle mesh and denser 3,500-angle
mesh. Source diagonal resistance, nonsymmetric inductance matrix, separate
voltage and torque PM vectors are kept; not replaced by an isotropic model.
No physical energy claim. Zero-sequence shift computes extrema over all five
phase waveforms. The compiler checks torque and phase from 1,000 actual map
nodes against independent scalar expressions.

Generated C/MATLAB 74 coefficient arrays agree exactly, but **fit source binding
is not established** to this published ZSC-smooth map. Independently applying
their selector and rational coefficients to the finite map produces large
cross-asset differences, both under selected region and oracle source region.
These are retained deployment guard failures, not claims of paper error or
failure of the original reported fit. Invalid cells excluded, no unguarded
outside-domain use. Do not accept the generated LUT as safe without matching
training map and denominator/physical limits. No controller closed-loop, full
source experiment or independent hardware acceptance.

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_laksar_fivephase /absolute/source > result.json
OEAL_LAKSAR_SOURCE=/absolute/source PYTHONPATH=src:. \
  python -m unittest discover -s tests -p test_frontier_laksar_fivephase.py
```
