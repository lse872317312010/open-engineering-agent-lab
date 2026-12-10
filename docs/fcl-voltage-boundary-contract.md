# FCL voltage eligibility, event delivery and fallback

A synthetic successor to #108 at `2fc4a0a7550a6ff94af0736471a8703847f3262b`.
[TI SPRACL1B §§4 and 8](https://www.ti.com/lit/an/spracl1b/spracl1b.pdf)
motivates testing a schedule-specific timing/modulation tradeoff. Its hardware
and modulation figures are not transferred to this fixture.

## Frozen controls

- Keep #108's 48 V, 200 MHz tick rate, 20-tick static compare/setup guard, and
  ideal logical pulses. Sweep 50/100/200 kHz and ready at 100/240/400 ticks.
  A half has H ticks. Fixed legal compare words are [G,H−G]. An all-new-edges
  immediate window is [ready+G,H−G] (up) or [G,H−ready−G] (down).
  The strict same-word two-extremum interval is their intersection. These are
  common-offset **new-word opportunity** ranges, not a selective-delivery rule.
- Project a sinusoidal differential voltage onto those ranges. Compare phase span
  to available span before any timing/old edge, then check against independent
  angle samples. Keep the 48 V/100 kHz/240-tick 36,000-angle dense sweep; require
  zero-current back-EMF for 10 pole pairs, 0.003 Wb, 7000 rpm to be entirely in
  the fixed envelope, partially in either all-new-edge single window, and absent
  in the strict dual window. Also test steady +1 A at id=0 using #108 parameters.
- At the pinned 100 kHz operating point, sweep 360 equally spaced angles,
  both polarities (±7000 rpm, aligned ±1 A), both half directions, and the
  previous and same-epoch new words for demand with either no iq or |iq|=1 A.
  Use the previous sample one half-period earlier for a common boundary
  word. Independent counterfactual half samples do not constitute a live or
  statefully executed switching sequence.
- Use #108's `decide` for fixed shadow, centered selective, and centered then
  common-mode relocation. Try centered selective first, because an unchanged
  leg outside the all-new-edges window may be legal. When relocating, choose
  the smallest magnitude offset in the allowed integer interval; retry the
  complete old and new changed-edge guard. No stale input, missed half, or
  out-of-range fixed target may become immediate. No clipping, vector scaling,
  changed controller, or implicit bypass of an old edge. If the relocated
  word is admitted, use it for that half while returning to original fixed
  target at the subsequent boundary. Otherwise use the original fixed plan.
- Verify line volt-seconds of each moved immediate vector equal its quantized
  target independently by logical-event integration. Verify deferred legal
  targets keep old active words and land unchanged at the next boundary.
  Record signed half-line areas, first sample-to-line difference versus holding
  the old word, and the first moment of absolute line activity versus that old
  word; that centroid is not a plant delay. Save clearance to the first
  current-half edge from the boundary, not both-sided ADC settling.
- Require controls for yield gain (up target [200,500,800] shifts +60), an old
  edge that is already past despite that relocation, span that fits only
  fixed load, an unchanged leg exemption outside the immediate window,
  exact accepted guard equality, and invalid fixed words not silently clipped.
- Archive the dense sweep, per-attempt scheduler data and summary JSON. No
  success threshold for relocation gain or closed-loop performance. No dead
  time, minimum-on constraint separate from the compare fence, sampling window
  validation, switching losses, hardware timing, or target torque-speed claim.
