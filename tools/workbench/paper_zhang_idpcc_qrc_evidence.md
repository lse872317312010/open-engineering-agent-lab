# Private Zhang IDPCC/QRC evidence

This standalone projection reads only the exact reviewed Wave77 result.json,
receipt.json and the pinned benchmark entry bytes in the current checkout.
It does not open the source PDF or rendered page, import Pillow/NumPy/SciPy,
or execute the source model or simulation. Hash pins are identity checks,
not adversarial-host attestation.

```sh
python -m tools.workbench.paper_zhang_idpcc_qrc_evidence \
  --root /local/reviewed-result --out /local/new-panel.html
```

Use the exact final2/final3 artifacts renamed to result.json and receipt.json.
The panel includes three source spectrum aggregate comparisons with
explicit DC/nonfundamental denominator ambiguity, seven source speed
window summaries, ten frozen QRC pole checks, all18 actual native rows
(including12 tracking failures), and three selected native d/q plots,
120 retained points for each axis/case. The plots have independent scales
and deliberately omit unretained points rather than implying source
measurements. No raw acquisition, source images or paths, actor weights,
original full numerical/closed-loop or hardware claims.

Fragment:
`render_local_zhang_idpcc_qrc(load_zhang_idpcc_qrc_projection(root))`.
No shared renderer/catalog changes.
