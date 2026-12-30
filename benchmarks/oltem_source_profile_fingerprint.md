# OLTEM Fig12 generalization-profile fingerprint: actual source dataset

[Sheng et al., DOI 10.3390/ai6080173](https://www.mdpi.com/2673-2688/6/8/173),
exact CC BY4 publisher [PDF](https://mdpi-res.com/d_attachment/ai/ai-06-00173/article_deploy/ai-06-00173.pdf),
21 pages, 4,246,244 bytes, SHA-256
`66fa55725a4bd296954e31da8f262d701dd3156d8a64e1eb95eb1ce4e6383417`.
Fig12 exact original embedded RGB 1557×822 pixel digest
`f239b672ac22c3bd189f0f6a6fb5aede7a8239a446ea90c4a9d79fa89b013c6f`.
Article §3.5 defines profile-wise8:2 train/validation and three generalization
profiles, but does not specify the IDs, full split, preprocessing/seed or model
weights. Do not assume a specific author training split or reproduce OLTEM
from a different model.

Actual dataset DOI10.34740/KAGGLE/DSV/2161054, author attribution Wilhelm
Kirchgässner, Oliver Wallscheid, Joachim Böcker; exact previously reviewed
CSV from authorized MathWorks archive is CC BY-SA4.0, not CC0.
300,061,411 bytes SHA
`78f3d150f0f2ad9c5dc7ff24dd12c00d386ad530f48c1589ad24fcd88867d3ad`;
1,330,816 samples/69 profiles. Source data and full trajectories remain local.
This diagnostic does not train a new model or export a reconstructed curve.
It reads exact original data, but saves only aggregate fingerprint scores.

Extract the visible green measured-reference ink, not blue prediction, in
four Figure12 panels. Calibrate each displayed axis and dashed boundaries
of the three segments separately. Exclude legend strip and ambiguously long
color extents, do not interpolate missing ink. Three green thresholds,
three x registrations, three y registrations yield 27 variants per segment.
For each variant compare all 69 actual profiles without length filtering,
nearest normalized sample on each profile. PM alone selects an inferred ID.
Separately rank the mean of the other three stator channel RMSEs against the
same 69 profiles; this is corroborating independent signal channels, not
statistically independent data or new hardware. Image guard ensemble is not
a guaranteed pixel or acquisition uncertainty. Independently use PM axis
ticks0→60000 and dashed width ±2px boundaries/anchors for a sample count guard.

All 27 variants in each segment identify the same candidate profile by
PM alone and by stator corroboration: 60,62,74, in order, 14,543/25,600/23,761
rows = 63,904 rows. Axis length guard contains each independently:
[14,050.6,15,000], [25,158.2,26,250], [23,259.5,24,326.9].
Nominal PM scores .536/.430/.895°C vs runner6.510/8.351/6.809°C;
minimum PM winner margins4.865/6.752/4.484°C over guards; independent
stator score margins7.199/7.984/10.400°C. This strongly supports candidate
holdout IDs, not explicit verified author metadata. Display alignment,
occlusion, author preprocessing and concatenation counts unknown; no exact
source sample equivalence claimed.

Compare the earlier independently fitted positive/reciprocal thermal-rate
baseline only if its exact reviewed Wave37 result summary is supplied.
Recovered IDs match its test set; prior sample-weighted MSE positive-rate
[21.2277,1.7533,3.9242,6.3219] vs reciprocal
[21.2731,1.7429,3.9307,6.3535]°C². Prior test transitions63,901 exclude
three initial values; OLTEM actual metric denominator, training/validation
split, feature engineering and initialization not known. Neither a fair
model benchmark nor author weights/model reproduction.

Keep all original reported metrics separately. Fig12 MSE
[3.63,.84,1.94,3.74]°C² and Max.Abs [5.83,4.34,6.02,8.21]°C differ
from Table3 full model MSE [3.77,.91,2.11,3.31] and Max.Abs
[5.7,5.4,7.3,9.1]. Table3 full model lowest MSE in all four channels,
but some alternative Max.Abs lower, e.g. no SC-SE in yoke/tooth/winding.
Same-run equivalence not established and no author-error assertion.
No full paper/hardware acceptance.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.oltem_source_profile_fingerprint \
 --source-pdf /authorized/local/oltem.pdf --dataset /authorized/local/measures_v2.csv \
 --baseline-result /authorized/local/reviewed-prior-result.json --out outputs/oltem-fingerprint
OEAL_OLTEM_SOURCE_PDF=/authorized/local/oltem.pdf \
 OEAL_OLTEM_SOURCE_DATASET=/authorized/local/measures_v2.csv \
 OEAL_OLTEM_PRIOR_BASELINE=/authorized/local/reviewed-prior-result.json \
 PYTHONPATH=src:. python -m unittest discover -s tests -p test_oltem_source_profile_fingerprint.py -v
```
