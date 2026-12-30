# Private Gu source-bound gain evidence

The standalone renderer reads only the exact reviewed Wave75 result.json,
receipt.json and pinned benchmark code bytes in the current checkout.
It does not open the source PDF or displayed render, import Pillow/NumPy/
SciPy, execute source math, or rerun the native model.

```sh
python -m tools.workbench.paper_gu_adaptive_gain_evidence \
  --root /local/reviewed-result --out /local/new-preview.html
```

Rename the exact final2/final3 reviewed results and receipt to result.json
and receipt.json in the local directory. Byte pins are identity checks,
not an adversarial-host attestation. Linked/mutated artifacts are rejected.
The panel presents eight source figure/color entries (including three
occluded blue traces without invented measurements), the strict source
intake failure, exact compiler unit refusal, all162 estimator rows, and
six retained native q-gain estimator series with20 points each.
No source images, raw acquisition, fabricated initial samples or author
full closed-loop/hardware acceptance.

Fragment: `render_local_gu_adaptive_gain(load_gu_adaptive_gain_projection(root))`.
No shared renderer/catalog changes.
