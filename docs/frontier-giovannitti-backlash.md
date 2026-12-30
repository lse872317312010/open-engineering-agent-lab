# Giovannitti et al. — backlash virtual sensor replay

[Paper DOI](https://doi.org/10.1007/s10845-022-01934-z),
[exact institutional paper](https://iris.polito.it/retrieve/e384c434-6cb3-d4b2-e053-9f05fe0a1d67/Giovannitti_et_al-2022-Journal_of_Intelligent_Manufacturing.pdf)
and [author repository](https://github.com/ElianaGiovannitti/Backlash-estimation).
Author repository EUPL-1.2, according to the repository and paper Section
Experimental Evaluation. No original source workbook, notebook, images,
printed parameter vectors, code or raw measurements are copied into OEAL.
The public institutional PDF was read online, not downloaded or independently
hashed. The source author repository files are externally supplied to replay.

## Source input pins

- Speeddata12.xlsx, 48,583 bytes, SHA-256
  `fc6dd8de7a125e48964b5a280a4af143845fd0212ca1988218822ff9d96d855c`,
  GitHub blob `30c4fc89fe1e579f4ba920cc50806eb24dee0c33`.
- Backlash_fit_30experiments_300_200.ipynb, 2,032,000 UTF-8 bytes, SHA-256
  `de0330e9b73fcf69dd40bccb564a5fbd115f8bc5a9909fdc126153260b02489d`,
  GitHub blob `46458ca68164c560dc592d9c436c1c6374cfe612`.
- The exact public author assets were retrieved via GitHub contents API
  for the independent read-only run. The notebook was parsed, never executed.
  The 30 printed parameter vectors and objective scalars were extracted
  from saved textual output, not reconstructed or copied into the repo.

## Scope and scientific findings

Notebook names Speeddata12.xlsx explicitly. The source workbook has a two-column
header and 2,401 original author **simulated** motor speed rows on a 2 ms time
grid, 0–4.8 s. The paper's Dataset creation describes 100 rps, 5 kg, and ten
simulated backlash conditions, distinct from its actual bench/industrial
experiments. The source workbook does not label a physical bench run or
independent hardware record, so we do not treat it as such.

The OEAL native equation DAG composes the signed sum of the 12 pairs with the
speed offset, and evaluates the printed Eq. 10 cubic. Explicitly external
gate, sine and exponential features are used for the pulse terms; this is
not a complete joint dynamics simulation or independently rerun CMA-ES.
A separate vectorized representation independently evaluates the same rounded
saved source parameters. All 30 x 2,401 replay evaluations agree to within
1.4211e-14 rps; reported notebook RMSE values agree within 5.190e-8 rps,
consistent with finite printed precision. Ten runs achieve RMSE below
.06 rps, one between .06 and .14, nineteen at least .14. Multiple minima
are retained, not normalized away.

The paper Table 1 fixes delay .204 s and repeat .408 s, whereas the notebook
uses .2 and .4 s. Substituting the paper periods without refitting raises
all replay RMSE values by .221–.436 rps. The notebook amplitude bound is
1.3 times the paper Table 1 range; 10 saved fits exceed the stricter paper
bound. Its code uses strict gate endpoints while Eq. 5 displays inclusive
boundaries. These are version/implementation differences, not proof of
paper error or comparability of optimized results under different constraints.

The paper Fig. 12 horizontal axis is A in rps; the polynomial Eq. 10
evaluated at literal A in rps gives a maximum gap error .00205488 rad
against the ten source theoretical pairs from Table 2 and Dataset creation.
The hypothesis of converting A from rps to rpm (multiplying by 60)
reduces the maximum error to 1.79791e-5 rad, but this is not the original
printed fitting RMSE 8.6983e-10 rad. The coefficients and input amplitudes
are printed rounded, and the exact author fit units have not been confirmed.
No calibrated absolute gap estimate for a different transmission is admitted
from the cubic. Source schematic gap is 2δ; this audit uses δ, not full gap.

Source Table 3 lists three repeated physical bench A values and Table 4
two industrial robot A aggregates. They are source reports only: original
hardware traces and calibration not available in these pinned files, while
Table 4 actual joint gap was not measured. Distinguish 30 optimizer runs on
a single simulation from 30 physical experiments.

## Replay

Acquire the exact two named files locally from the author repository, then:

```bash
PYTHONPATH=src:. python -m benchmarks.frontier_giovannitti_backlash --source-root /private/author --out /private/new.json
PYTHONPATH=src:. python -m benchmarks.frontier_giovannitti_backlash --source-root /private/author --out /private/new.json --verify-only
OEAL_GIOVANNITTI_SOURCE=/private/author PYTHONPATH=src:. python -m unittest discover -s tests -p 'test_frontier_giovannitti_backlash.py'
```

Optional openpyxl is required only to read this operator-local workbook.
The canonical result is aggregate-only; source replay on reviewed exact
assets returned SHA-256
`2048e222c0788947703321f708485a8190ff3f6df118c5fb334da3c696ee6591`.
No complete source numeric reproduction (Fig. 12 fit or full CMA-ES),
native closed-loop or hardware acceptance is asserted.
