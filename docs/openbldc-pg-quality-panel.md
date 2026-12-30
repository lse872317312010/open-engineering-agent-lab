# Operator-local OpenBLDCData PG quality panel

A standalone optional technique artifact, not a paper DOI, portfolio entry,
catalog supplement or scientific acceptance result. It verifies exact
notebook, README, license, diagnostic code and result SHA, parses saved
notebook labels only, and never runs the diagnostic or author notebook.
Raw canonical CSV remains unavailable (HTTP404); no raw source is read.

Render from the existing source-bound diagnostic receipt:

    PYTHONPATH=. python -m tools.workbench.openbldc_pg_quality_panel \
      --source-root /absolute/source --result /absolute/result.json \
      --result-sha 76a52d72104a9c6f69f3f6f0a212c77013b429f26ed10e2944d063cb7d9c496a \
      --out /absolute/openbldc-pg-quality.html

The single HTML is offline, includes no external images/scripts/raw source
or local source paths, and clearly labels saved author outputs versus
independent synthetic constant-speed quantization. Contains source
attribution and CC BY 4.0; no measured clock/PG chronology/current/torque
claim. Do not attach to an arbitrary paper: its own technique panel is
the intended delivery.
