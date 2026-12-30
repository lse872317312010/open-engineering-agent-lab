# Zhu et al. 2020 deadbeat-current prediction: 1.5-period horizon

Source: Electronics 9(8)1325 DOI 10.3390/electronics981325, CC BY exact
publisher PDF 17 pages 18,226,586 B SHA256
d661adb250c76e0f7df73697cbeea46a1c7b95cfa0de38558075ea3adc44d087.
Strict source importer refuses 33 embedded control glyphs, pages1/3/4/6/7/8/9.
Actual pdftotext raw 66,338 B SHA
7024b8c97c4e48c535385971921ef7c898b0543cd76729a5e17af581924c5417.
Extraction duplicates/garbles equations; visible source pages7/8 hash pinned.
No cleaned replacement. Typed Eq22/23 scalar relation separately anchored;
six compiler comparisons exact, missing Ts version fails dimensional checking.

Operator-local exact PDF and pages required; no raw redistribution.
Render local pdftoppm at 150dpi: -png -f 7 -l 8 source.pdf page;
-f 12 -l 15 source.pdf raw (PPM). PPM12/14/15 and PNG7/8 pins in entry.

    PYTHONPATH=src:. python -m benchmarks.zhu_deadbeat_prediction --pdf /local/source.pdf --pages /local/ --output /local/new.json

Figure5 sample midpoint, update next PWM boundary. Actual sample-to-sample
1Ts consists of half prior held voltage and half next; illustrated
end-of-next-PWM horizon 1.5Ts is not measured next midpoint.
Eq22 literal inductive term omits Ts, q cross sign negative; Eq23/24 have
3Ts under id=0 assumption. Independently subtracting Eq24 and Eq23 gives
flux term -6Ts*omega*(psi_actual-psi_nom)/(3 R_actual Ts+4 L_actual), not
printed positive term without Ts Eq25/28 (not A). At 1.5x controller flux,
conditional 3000rpm, +3.211A versus printed numeric -5351.988 (A/s).
Eq29 visibly PLUS flux despite garbled extract. Eq29 d voltage lacks
measured d current resistance or inductive correction; source d reference
zero does not prove actual d=0. K3 exact value absent. Eq34/36 Jury scalar:
ratio1.5, K3Ts .05 stable, 2/3 boundary radius1, .7 radius1.0337. Actual
timing-extended plant and saturation not covered by this scalar claim.
Zero-gain polynomial pole1 (unforced compensation state), not strictly stable.

Source Fig10 3000rpm/.2Nm: actual colored trace extents with 3/6px guards,
proposed d/q error peaks .523/.459A exceed .4A display claim even 6px
(q narrowly). Fig14a 1000rpm unloaded position display peak4.612deg >4deg
even 6px; other five trace windows within4deg. Fig14e caption 3000rpm .4Nm
conflicts with prose unloaded; unresolved. Numerical displayed extents,
not raw waveform samples or author-error claim.

Native conditional: SPMSM source R=.0113Ω, L=.322mH, psi=.011Wb, p4,
Ts100us, fixed true3000rpm, .2Nm-derived amplitude invariant target3.0303A,
initial zero, step tick10. Rated36V assumed conditional DC bus and circular
modulation limit; actual bus, K3, exact phase command epoch unavailable.
Stationary voltage transforms at load start or applied PWM midpoint, both
retained; source exact convention not inferred. Native PMSM RK4 two
subdivisions per half-hold vs independent exact complex stationary hold.
Compare measured next midpoint vs calculated end-of-next-PWM boundary,
hypothetical K3Ts .05/.7, source stated L/flux controller1.5x. Source Eq29,
derived full Eq22 (physical signs and Ts), conventional Eq20, exact horizon.
18 branches /10,800 ticks /21,600 half holds, all numerical paths completed,
local max independent error3.245e-8 A. Four branches and1,372 samples
exceed rated torque-derived amplitude19.242A; no author current limit known.

Nominal source29 sample/boundary RMS .08542/.06590A; exact-horizon
.10683/.03564A, modeled boundary is not sample (conditional clipping).
L1.5 source29 K3Ts=.05 terminal d−45.986 A and q error .06975 A, while
derived full Eq22 d−.1896A and q approximately zero. Actual source plots
show d near zero after compensation, conditional source29 does not reproduce
that. Nominal source29 start epoch vs midpoint: 514 command clamps and
18.28 A tail maximum error. No source Luenberger/PLL/speed loop/sensorless
or hardware claim, no full scientific acceptance.

Publication stages both files same-parent, preflights both names before
source reads, flush and fsync, no-overwrite hard link, receipt last as
completion marker. On ordinary failure clean only our staged links and
preserve collisions. Not a crash-atomic pair or adversarial directory guard.
