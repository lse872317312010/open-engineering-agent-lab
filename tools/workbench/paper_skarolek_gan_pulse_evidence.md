# Skarolek private numerical evidence projection

Operator-local exact reviewed result and receipt as result.json and receipt.json.
The loader verifies exact PDF/page source identities from the sealed aggregate,
result and receipt bytes, benchmark entry and seven core dependencies. It
does not read raw PDF/pages or rerun experiments/network.

    python -m tools.workbench.paper_skarolek_gan_pulse_evidence --root /local/evidence --out /local/new.html

Private workbench fragment:
render_local_skarolek_gan_pulse(load_skarolek_gan_pulse_projection(local_root))
from tools.workbench.paper_skarolek_gan_pulse_evidence.

Numerical-only source evidence, 100 kHz carrier vs25 kHz current sampling
and calculation, 10 Hz LUT update, nine measured input-power comparisons
and denominator uncertainty, displayed temperature maximum vs same marker,
11 source LUT markers and cubic interpolation, source pulse-rule ambiguity,
5 conditional voltage cases and all7 native differential cases. Conditional
voltage vector nonfundamental ratio is not THD; no author numeric THD,
feedback controller, switching losses, hardware or scientific acceptance.
Pure standard library; changed identity fails closed.
