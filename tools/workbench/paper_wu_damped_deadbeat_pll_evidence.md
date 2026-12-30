# Wu DDCPLL private numerical evidence

Supply operator-local exact reviewed result.json and receipt.json.
The projection binds the source PDF and page PNG hashes from the
sealed result, accepted strict 19-page intake, exact result and receipt,
benchmark entry and seven core dependencies. It reads no raw PDF/pages,
does not run experiments/network, and omits all retained per-epoch traces.

    python -m tools.workbench.paper_wu_damped_deadbeat_pll_evidence --root /local/evidence --out /local/new.html

Private workbench fragment:
render_local_wu_damped_deadbeat_pll(load_wu_damped_deadbeat_pll_projection(local_root))
from tools.workbench.paper_wu_damped_deadbeat_pll_evidence.

Numerical-only source parameter, Eq27 sign/neglected term and independent
quadrature, source HIL display and approximate ramp uncertainty,
eight linear PLL comparisons and all 20 conditional native current loop
branches. No source raw trajectory, full author PLL/HFI, actual hardware
or scientific acceptance. Pure standard library; identity mismatch fails
closed. Fixture-free tests explicitly skip exact-source result checks.
