# Supplemental operator-local Katz thermal panel

Call `load_katz_measured_thermal_projection(result_path, result_sha, historical_row, author_repo=None)`
then `render_local_katz_measured_thermal(projection)`. The row is the actual classic 8.3 entry from
`docs/classic-paper-roster.json`, not a new DOI or catalog entry. The reviewed aggregate digest,
historical identity, exact measured-thermal benchmark bytes, private source fingerprints and
scientific/hardware acceptance flags are checked. Supplying a local author checkout additionally
checks actual committed and working-tree source bytes without executing author MATLAB.
Without that optional check, the panel explicitly states the author files were not re-read.

The two time-reset blocks are summarized once; mean/last duplicate policies are separate rows.
Signed/clipped net electrical-to-shaft proxy and lookup-domain segment energy are distinct;
longest-segment predictions are not measured motor temperature. Historical PDF SHA is not a current
PDF check. No source bytes, raw records, local paths or fabricated traces are rendered.
