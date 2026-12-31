# Wang Fig4 private numerical current-consistency supplement

Existing Wang source DOI10.20965/jrm.2026.p0928. The opt-in panel requires
exact source PDF, new result, prior reviewed Fig5 result, full canonical
unjoined row, raw manifest row and manifest hash, exact runtime code hashes.
The shared renderer validates the manifest first and only then normalizes
metadata-only queue join fields. No model execution or source image parsing.
CC BY-ND original source and waveform/chart data stay private; only reviewed
numerical bounds and conditional torque residuals are displayed.

```
PYTHONPATH=src:. python -m tools.workbench.paper_experiments \
 --catalog /local/verified-queue.json --include-historical \
 --local-wang-ssfm /local/old.json b17b61c4fd14c1d400aac6e787d4e1986d988fcf8adaa979487325df807ed0a0 /local/exact.pdf \
 --local-wang-ssfm-current /local/new.json 43fb428ec0f2e335f57d643ca9c3769860ea1a4a6bcaa81342cdfad52f7fc923 /local/exact.pdf /local/old.json \
 --output /local/new-private.html
```

Prior SSFM Fig5 pane preserved; new option works alone or appended. Fig4
current equal-x centroid sensitivities differ from broad visible ink ranges;
calibration from .1 only, no fitting other velocities, .3 direct prior-red
comparison unavailable. Old tail-line extrapolation separate. Literal model
ratio 1.439 excludes broad source1.007–1.291 in conditional same frame.
Torque residual is conditional numeric torque under assumed common SI frame,
not measured force or actual torque constant. Source Fig4/Fig5 may share data;
152 ideal mechanical torque-port corner checks, zero integration steps, no
author source closed loop or independent physical hardware acceptance.

Actual verified queue combined normal/minimal output 476221B SHA-256
`3b7b384397bc117b00004b460a161d4004c6e49fcee6e62e699e10677944e3d8`.
One new fragment7028B SHA-256
`d58029fbf42106ce0c5ccc110a110cf5cff0827b9e9edc5b2ebf5369e4909be4`;
removing that fragment restores exact previous SSFM-only page. Default
464350B SHA-256 `3f5d5b7a3899e7eedfb2e17fc9e11a86e10b4c200d1bf4d62325e32eb1c630be`
unchanged. Catalog changes require explicit evidence review, never silent
promotion or rewriting prior provenance.
