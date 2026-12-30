# Local reviewed Liu classic3.2 Fig2 numeric evidence panel

This private read-only supplement binds canonical Fig5/6 catalog
identity, historical classic3.2, exact source PDF, Fig5/6 legacy
code, supplement, PMSM/RK4 cores and final reviewed aggregate
SHA-256 `c134741ff0e68e88e25620f981de7a2f519fbfffebe11a583fc8024e646dad5f`.
Initial draft SHA-256
`5abc689f2033b9e6060bc2750f53a9e3bc4e678e1746b924a693276b1153b5d0`
is provenance only (incorrect upper R-axis border calibration);
the loader rejects draft input.

```sh
PYTHONPATH=src:. \
OEAL_LIU_RANK_FIG2_RESULT=/absolute/reviewed-result.json \
OEAL_LIU_RANK_FIG2_PDF=/absolute/source.pdf \
OEAL_LIU_FIG10_RESULT=/absolute/prior-cooling.json \
OEAL_LIU_SERIES_RESULT=/absolute/prior-series.json \
python -m unittest discover -s tests -p test_paper_liu_rank_fig2_evidence.py
```

Actual exact source/final aggregate required, previous Fig9/10
aggregates optional for regression. Both normal/minimum runtime
support read-only rendering, no rasterization. Shows source data-tip
timing ambiguity, conditional null ratio, seven graph comparisons,
wrong-sign/physical negative-R refusal, actual native excitation
contrast and nominal/effective-L disagreement. Source operating
point, full LMS, measurement and hardware unconfirmed; no original
source images, raw graph or private paths displayed.
