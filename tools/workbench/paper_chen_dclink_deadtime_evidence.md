# Private Chen DC-link dead-time evidence panel

Operator-local Wave53 exact derived result and receipt. Binds original PDF
SHA, strict failed extraction hash and typed Eq8/15, benchmark/core bytes and
sealed result; verifies Table4's independent arithmetic and RMS aggregates
from retained native results. No PDF, source images, native raw traces, raw
hardware, compiler or simulation rerun is required for rendering.

All 33 conditional 36-phase cases retained, including engineering voltage
rejects and fixed-current-sign nodal failures. Displays the wrong estimator
port, starting vs midpoint sample, stale sign and independent charge/state
checks. Source sector-code labeling is not silently corrected; author's
hardware full-torque values are context only. Rated 610V is not confirmed DC
bus, and circle reject is not global author infeasibility. Never claim full
closed-loop or source/hardware reproduction.

```sh
PYTHONPATH=src:. python -m tools.workbench.paper_chen_dclink_deadtime_evidence \
  --root /authorized/local/reviewed-run --out new-local.html
OEAL_CHEN_DCLINK_EVIDENCE_ROOT=/authorized/local/reviewed-run \
  PYTHONPATH=src:. python -m unittest discover -s tests -p test_paper_chen_dclink_deadtime_evidence.py
```

`render_local_chen_dclink_deadtime(load_chen_dclink_deadtime_projection(root))`
returns a private workbench fragment. No source data or raw traces distributed.
