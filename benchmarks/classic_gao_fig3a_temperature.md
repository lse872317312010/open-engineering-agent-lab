# Gao 2017 Fig3(a) same-data marker display audit

DOI 10.1109/IROS.2017.8206141. Exact authorized first-author PDF,
1,423,712 bytes SHA256 bd60e493be864429e03e7c77d7dd1b153e536d1012dac8e7b3f0541093ac4313.
Source pp3029–3030 Eq9, Table I and Fig3(a). Earlier evidence
Fig2, Fig3(b), Fig5, Table III, Eq16 operating point and paired
identification retained, not rerun. Source text overall temperatures
14–40°C, Fig3(a) vector legend specifically black15/cyan20/orange25/
blue30/magenta35/red40°C, manually read glyphs and bind legend colors.
Actual plot axis tick positions x85.43354/272.05104 at −100/+100 deg/s,
y192.00157/67.33463 at −300/+300‰. Source uses motor current scaled
by permillage of rated current to represent torque. No Nm conversion,
rated output torque or transmission efficiency inference.

Six temperatures each 82 circular vector marker primitives, 41 each
direction (492 total), verify actual cubic-path count/type/color/size
and position, exclude connecting lines and legend. Some markers may
be overdrawn by neighboring series; these are encoded vector centers,
not all separately visible marks and not author raw samples. Distinct
nominal temperature series, no actual measured temperature deviations,
weights or raw data. Source Eq9 and all printed Table I parameters
as-is; compiled existing OEAL Eq16 at zero load equals Eq9. Decimal40
independent formula on each marker center. No fit, no held-out branch,
no raw trajectory reconstruction. Both signed branches and aggregate.
Numerical unit negatives: prior temperature-independent Eq8, rad/s
numeric value wrongly fed as deg/s; Kelvin, below14°C, above100deg/s
reject existing source-domain feature adapter.

Marker box covers full plotted circle extent on both axes, independent
axis-end ±0.2pt from grid width (~0.27pt). Corner affine calibration
gives conservative coordinate boxes for these declared sensitivities.
Within each nonzero same-sign interval Eq9 monotone; evaluate endpoint
predictions against signed ink extent. If speed or friction interval
crosses zero, exclude only from bounded RMSPE denominator (retain
center statistics and report excluded count, do not impose static
breakaway). Per-marker lower relative error = interval separation /
max abs observed; upper = max cross-end distances / min abs observed.
Aggregate squared RMSPE bounds treat markers independently, conservative
sensitivity not a confidence interval. Center RMSPE equals ordinary
sqrt(mean(((model-observed)/abs(observed))²)) of encoded display
centers. Source reports <.02512 on own all-valid calibration data;
ours cannot prove same masks/weights/metrics or true fitted error.
No holdout or new experiment, no actual model/hardware admission.
No publication of source assets or marker coordinates.

Run stdout-only, no repository or source writes:
PYTHONPATH=src:. python -m benchmarks.classic_gao_fig3a_temperature /authorized/exact.pdf
Optional PyMuPDF required for actual exact vector extraction; minimal
tests verify arithmetic and no raw decoder.

Actual 492 encoded marker center evaluations: RMSPE 2.127657%, all
six source temperature group centers 1.624/2.099/2.408/1.574/1.460/3.116%.
Center temperature-independent Eq8 13.892533%, wrong speed-unit 51.431612%;
these are point-center numerical negatives, not robust model-selection
against overlapping uncertainty. 12 sign-ambiguous speed boxes (one
per direction per temperature) retained in centers but excluded from
interval scores. All480 remaining source boxes overlap Eq9 with declared
full marker support; bounded-subset center1.941726%, conservative
RMSPE [0,9.512808]%. Hence source <2.512% is compatible, not certified
on original raw data or independently validated; at 40°C center3.116%
alone exceeds source pooled reported limit, not author error.
The two black end markers exceed ±300 tick centers but lie inside actual
plot background, retained rather than silently clip/drop. Independent
compiled/Decimal error≤5.69e−14 permille.
