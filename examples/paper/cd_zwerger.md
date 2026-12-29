# Zwerger and Mercorelli, ISA Transactions 158 (2025), 452–467

https://doi.org/10.1016/j.isatra.2024.12.037
https://pubdata.leuphana.de/server/api/core/bitstreams/8e95230d-1069-4407-b4d3-de0250bbaaac/content
Independent partial transcription of pp.455–459 and 464–465. No code from the listing.
Plant Eqs1–7. Neglect derivatives of inductance in the voltage equations.
Apply an independent synthetic current-dependent pair Ld(iq), Lq(iq) held
at each left endpoint. Compare dq RK4 with an augmented exponential per hold.
Polynomial Eqs9,17,18. Write f(i)=ai³+bi²+ci+d, g=f′, g′=6ai+2b.
Both curves are functions of iq. Eqs13–14 appear to omit the linear column.
Decoupling Eqs33–35 and PI Eqs39–40. Add (R+λL)i and
ω[−Lq iq,Ld id+ψ] to PI voltage to obtain Eq35 in the matched case.
Eq34 separately displays extra q-axis resistance and derivative feedforward.
Test this as an additional causal backward-difference hypothesis.
Current Eqs41–42. r=λi+v/L, i1=i+Tr. v is the virtual PI voltage.
Inductance Eqs43–46. L1=L+T g(i) r. The d-filter uses id despite Eq17.
Listing p.465 lines 32–35,39–46. A competing recurrence uses i1 instead of
r. Use a numeric 1/s multiplier solely to expose the dimensional discrepancy.
The listing is shown only for d. Applying that pattern to q is an assumption.
Cross alternative. Use Ld1=Ld+f(iq1)−f(iq) with measured exogenous q
current endpoints. Treat these increments as known inputs. No derivative of
future information is supplied to the controller. Retain the body q filter.
Jacobian Eqs47–50,66–69. i1 derivatives are 1+Tλ and −Tv/L².
L1 derivatives are T(g′ rate+g ∂rate/∂i) and 1+T g ∂rate/∂L using
the rate of each branch. An independent complex-step test differentiates
the unexpanded recurrence with fixed virtual voltage.
Prior Eq61. Predict covariance J P Jᵀ+Q. Scalar measurement is next current.
Gain Eqs62–64. Use H=[1,0], K=Pminus Hᵀ/(Pminus_ii+Rv), then posterior
x=xminus+K(measured−i1). Compare with a separate matrix implementation.
Covariance Eq65. Update (I−KH) Pminus and compare with Joseph form.
Store the current variance first. Listing lines 67–68 label them in reverse.
Fig.1. MTPA with instantaneous estimated inductances fixed is an independent
implementation. Solve x(ψ+D x)³=D[Tref/(1.5p)]² for x=−id≥0, D=Lq−Ld>0.
Only accept positive estimates, valid saliency and covered currents.
§6 switches estimates sequentially within one second. Actual switching
epochs, nonlinear tables, Typhoon setup, gains and noise realization are unknown.

Curve audit. pp.456–458, Figs4,5,7, Eqs9–18 and §7.3. Read the plotted
red markers and blue fitted line manually at the eight abscissas, spaced by
50 A. Pixel ordinates increase downwards in the 1191 px wide PDF rendering.
Fig4 uses id = −350..0 A. Figs5,7 use iq = 0..350 A. Compare full cubic
and a restricted model with no first-order term, as displayed in (13)–(14).
The latter is an interpretation of a typographical ambiguity. Fix x from
axes. Compare vertical disparities with ±2 px markers and ±5 px curve
sensitivity, propagating each y perturbation through the linear LS map.
These are trial reading errors, not confidence bounds or author numbers.
The optional figure simulations use full-cubic Figs5,7 approximations as
a proxy plant. For Ld driven by id use Fig4. For Ld driven by iq use Fig5.
For Lq use Fig7. Use nominal 100 μs from §7.4. The upper schedule
20→85→155 N m probes both reported ranges on p.460. Full maps, coefficient
files, transitions and Typhoon recordings remain unavailable.
