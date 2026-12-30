# Local reviewed Briz classic5.1 Fig20 evidence panel

Opt-in read-only numerical projection, additive to older Briz Fig11,
Fig12/13, Fig14/15, Fig17 and Fig21 evidence. The canonical historical
row, exact PDF, benchmark, prior Fig21 helper and native core, and
reviewed result SHA-256
`87ee3c8418653472ae7ed9f8936365e9d17c70b23662806153eeb30cb65af227`
are pinned; mutated or linked inputs fail closed.

```sh
PYTHONPATH=src:. \
OEAL_BRIZ_FIG20_RESULT=/absolute/reviewed-aggregate.json \
OEAL_BRIZ_FIG20_PDF=/absolute/original-source.pdf \
OEAL_BRIZ_FIG21_RESULT=/absolute/older-reviewed-aggregate.json \
python -m unittest discover -s tests -p test_paper_briz_induction_fig20_evidence.py
```

The actual source and local aggregate are required to render; prior
Fig21 aggregate optional for the regression test. Both standard and
minimum environments support read-only rendering without rasterization.
32 source ink union rows show 288 correct-frame candidate predictions;
the comparison table retains wrong-frame counts and inability to
identify rated slip. The dedicated local peak table retains all three
failures even when broad ink union matches. Periodic-initial native
reference errors and finite zero-start terminal errors stay distinct.
No original plot image, raw source, private path or invented timeline;
analytical original graph, not hardware or full scientific acceptance.
