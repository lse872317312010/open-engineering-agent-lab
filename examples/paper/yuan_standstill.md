Self-authored equation transcription; Yuan et al. DOI 10.1109/TIE.2025.3567673; Eqs. 5-6, 15-16; Sections III.D, IV. Standstill specialization only, no source PDF bytes archived. Author manuscript: https://ira.lib.polyu.edu.hk/bitstream/10397/118336/1/Yuan_High_Damped_Digital.pdf .
Scalar q-axis, one computation delay, prior compensated command storage. Synthetic .1 A exogenous input; no saturation, no PIN antiwindup, no rotating extension.
err: ref_q - current_q
v: c0 * err + c1 * e1 + c2 * e2 - a1 * v1 - a2 * v2
cmd: v - ra * current_q - sigma * cmd_prev
e2_next: e1
v2_next: v1
