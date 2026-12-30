# LuGre classic 6.1 velocity observer private aggregate evidence

Use standalone read-only APIs
`load_lugre_velocity_projection(result_path, result_sha, pdf_path, catalog_row)`
and `render_local_lugre_velocity(projection)` in
`tools.workbench.paper_lugre_velocity_evidence`.
Pass normalized absolute operator-local paths. The result must be the reviewed
aggregate SHA-256
`22769290b7cdda8a3baee866a5502ef50e644f762efb57885e41156d1f210389`
and exact original PDF SHA-256
`f9916aa030348ae2eb2a42b29b05b179f9a89a8eda47881f7ef26136fe5cfc7a`.
The canonical catalog row must bind DOI 10.1109/9.376053, classic36 / 6.1,
operator-local, module `benchmarks.classic_lugre_velocity` and exact
reviewed executable SHA-256
`8af9c3afde080e6c2602cddcdf4514d95a08b1175b2f0bc34f759addefb47242`.
Different result bytes, caller-resealed results, symlinked source/result,
wrong cohort/code and wrong original PDF reject. Root owns canonical
catalog and shared HTML renderer wiring.

The panel shows all ten actual aggregate case rows (330,000 native RK4
steps), whole-trajectory tracking RMS and peak, terminal true vs measured
velocity RMS, held force-estimation endpoint error, sampling-clock
contrasts, parameter/sensor failure conditions, exact source Table I
parameters versus assumed controller H/k, nominal continuous transformed
DOP853 and direct energy identity, negative adaptive same-equation
comparison, compiled held-force/observer errors and half-grid numerical
check. The source paper does not specify the tested velocity waveform,
H/k, sensor accuracy, discrete clock or original raw hardware records.
The displayed computation has no independent hardware or complete
publication acceptance. No source bytes, figure image, local path,
raw waveforms or invented traces are output. This panel does not invoke
the numerical solver; SciPy is unnecessary to read the reviewed result.

Test (actual local files):
```sh
PYTHONPATH=src:. OEAL_LUGRE_EVIDENCE_RESULT=/path/to/result.json \
  OEAL_LUGRE_PDF=/path/to/paper.pdf python -m unittest discover -s tests \
  -p test_paper_lugre_velocity_evidence.py -v
```
See `docs/classic-lugre-velocity.md` for the separate native reproduction.
