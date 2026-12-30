# Zhang fixed24 source lock: existing IP/IPF runtime interface

DOI 10.3390/machines13070573, original publisher static PDF (17 pages,
1,054,176 bytes SHA 780913d51add32875551285fadb8563d0db3f81d484a407ecbb4157c1d1ab063).
Independent publisher correction DOI 10.3390/machines14121507,
18 December 2026, 1 page 110,545 bytes SHA
f80060aa067b27296e99fc6a7ffe629e36c98633c7642b4fc68528efec2162b9.
Both CC BY 4.0 sourced from public publisher static asset; no source PDF,
image or raw waveform redistribution. The retrieved static original still
prints Eq8 missing both factors of s; separate correction explicitly restores
them. Old reviewed Track E design already uses corrected polynomial; preserve
Table3 literal gain conflict (.521) versus Eq30 1.5215230518. Source Table6
mechanics, Table7 settling and .3s disturbance epoch verified; magnitude,
actual current controller, timing, damping and author raw records unknown.

**Historical archive guard remains refused.** Exact main 7880ac6 has original
Track E native digest expected5253c019... but actual91fba8ec...; original
track_e evidence.provenance rejects, including sampled closure archive entry.
This standalone source-locked diagnostic does not modify either historical
guard or core paths, nor attest historical archive result on new runtime.
Exact current runtime files and prior mechanical/drive adapter are pinned,
including source transcription. Use native existing sampled closure drive.run,
not a new solver. Four source-conditioned *bounded prefixes* reuse existing
synthetic drive settings and native current PI/FOC/multiphysics: equal IP and
IPF 16 each, .75A reference cap IP64, 12V bus IPF630, total726 controls and
7260 native integration substeps. Compare independent measured angle
difference, integral, inertial lag, current and radial voltage reference,
clamp flags and applied command delay. IP and IPF requests start at tick1/2,
held voltage2/3, actual q current3/4; reference cap begins50 and undervoltage
voltage limit620. No full settling metric or old 12×12000-cycle replay, no
author physical overload/limit claim. Four invalid design parameters and
reversed torque sign counterexample retained. Table3 literal three coefficient
errors ≈1 versus corrected <1e-15, not proof any author issue beyond printed
conflict. Historical complete simulations and their failure modes remain
separate, not dropped or revalidated.

Use exact two local source files; no network in runtime.
```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.zhang_ipf_source_lock \
 --pdf /private/original.pdf --correction /private/correction.pdf --out /private/fresh.json
# --verify-only compares exact replay bytes. Poppler pdftotext required.
```
No complete scientific/source numerical/hardware acceptance. Canonical V1
catalog is not modified; this is a proposed future operator-local entrypoint
only after authorized capacity resolution.
