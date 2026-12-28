# Zhang, Xie, Hou & Wang · IP and IPF

[Machines 13(7), 573](https://www.mdpi.com/2075-1702/13/7/573),
DOI 10.3390/machines13070573, CC BY 4.0. Derived transcription of the
18 December 2026 version. The [correction](https://www.mdpi.com/2075-1702/14/12/1507)
restores both missing factors of s in Eq. 8. Table 3 still prints 0.521.

## Continuous state and port map

Eq. 1 and Fig. 2 are a direct, undamped elastic shaft. Motor and load
angles are in rad, speeds in rad/s, all torques in N·m. OEAL's order is
θm, ωm, θL, ωL. The shaft torque is Ks(θm−θL). The paper adds TL to
the shaft torque on the load, so the native opposing load port is −TL.
Ratio one, no friction, transmission error or damping. Only inertia and
viscous drag in the motor dataclass are read by the mechanical RHS.
Motor torque is ideal. There are no electrical, PWM or thermal dynamics.

Fig. 2 puts proportional action on measured motor speed alone. Append
the integral torque z with dz/dt = KI(r−ωm). IP applies u = z−KPωm
directly. IPF appends Tm with dTm/dt = (u−Tm)/Td. Update continuously
at every native RK4 stage. The initial state is zero. The reference and
disturbance steps are right-continuous, fixed over a whole integration
interval. A row at a step records the new input and continuous state.
At the final row no new integration is performed.

## Parameter design

For inertias Jm, JL in kg·m² and stiffness Ks in N·m/rad, Eq. 3 gives
R = JL/Jm and wa² = Ks/JL. Write a = ζ₁ and b = ζ₂. IP uses Eqs. 13–16,
b = R/(4a), KI = Jm wa² and KP = 2 Jm wa(a+b).
IPF uses Eqs. 27–36. For 0 < R ≤ 16/9 and
(√(1+R)+√R−1)/2 ≤ a ≤ 1, let b = (√(1+R)+1)/(2−(√(1+R)−1)/a)−1,
w = wa(1+R)^(1/4) and g = 1+2(a+b). Then Td = 1/(wg),
KI = Jm w⁴/(wa²g) and KP = Jm w³/wa². Thus (KP/(Jm wa))⁴ = (1+R)³.
For R = 3/4 the right side is 343/64. Even allowing rounding to three
decimals, Table 3 fails this constraint. Run the three printed Td, KI/Jm,
KP/Jm triples intact as counterexamples. Their b and radius columns describe
design targets, not the realized poles.

## Scope, inputs and independent observations

* Sections 4.2 and 5 normalize wa to 1 rad/s. Choose Jm = 1 kg·m²
  as a reporting base, JL = R Jm and Ks = JL wa². The speed step from
  zero to 1 rad/s follows the plot axes. These bases do not identify
  the experimental rig. Use 10 ms integration/reporting steps.
* Fig. 6 ends at 30 s. Use its three a values (0.75, 0.85, 0.95).
  Figs. 7–9 use a = 0.95. In Figs. 10–11 the R = 1 disturbance starts
  at 30 s, with no published magnitude. Probe the transfer at TL = −1
  N·m for the next 30 s. Compare only the pre-disturbance peaks to these
  plots. A unit sensitivity run cannot reproduce their post-step amplitude.
* The figure check uses the publisher's 1000 px wide g006, g010 and g011
  renderings. Top-left origin, y downwards. Use frame bounds for 0–1.2
  rad/s and 0–30 or 0–60 s. Read first load peaks from the dotted,
  dash-dot and solid traces in Fig. 6, and solid load traces in Figs. 10
  and 11. Pixel coordinates are in the evidence. Allow ±3 vertical and
  ±4 horizontal pixels for stroke width, broken lines and axis calibration.
  This approximate visual comparison has no status as author data.
* Section 6, Table 6 supplies Jm = 1.30, 1.78, 2.32 times 10⁻⁴ kg·m²,
  JL = 1.30×10⁻⁴ kg·m², Ks about 2.33 N·m/rad, and r = 50 rad/s.
  Use the unrounded inertia ratios. The experimental damping settings
  are unspecified. Sweep the same three published design values, never
  fit to Table 7. Stop at 0.3 s just before the unknown disturbance.
  Use 100 µs integration/reporting, independent of any hardware clock.
  The 5% settling calculation requires both speed traces to remain
  inside the band through this finite window. Table 7 gives no channel
  rule. Lack of raw samples, inner-loop and sensing details precludes
  validation of the experimental times.

Reference checks use an independent matrix exponential in shaft torque
coordinates, frequency samples of Eqs. 4–6 and 17–19, and the coefficients
of Eqs. 8 and 21. Budget 2e−6 in each recorded state/torque SI unit,
1e−10 for scaled transfer and design residuals. The printed branch must
fail coefficient matching and overshoot the plot range. Negative tests
reverse TL, perturb the clock and restore parasitic losses. Only the
explicit polynomial implications have Lean proofs.
