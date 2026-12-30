# He Table4 source-conditioned physical excitation and sampling aperture

Existing DOI 10.3390/s26031072, CC BY 4.0, exact publisher 23-page PDF
SHA in the prior source-sweep benchmark. Original pages 12 and 17
rendered by Poppler at 150 dpi, exact PNG SHA pins. Strict native source
intake accepts 23 pages. No PDF, images, raw source or author logs bundled.

    PYTHONPATH=src:. python -m benchmarks.he_table4_excitation \
       --pdf /absolute/authorized/source.pdf --pages /absolute/local/pages \
       --output /local/new.json

The existing FFRLS/acquisition evidence used 500/2000rpm at 4Nm;
the earlier Table4 static sensitivities used arbitrary independent dq
states. This distinct narrow gate uses fixed 3Nm Table4 conditions
500/1500/3000rpm, 0.5A sinusoidal d injection, 4kHz PWM/control.
The source explicitly states 10Hz in Section4.1 (2000rpm/4Nm); Table4
Section4.2 repeats 3Nm and 0.5A but not frequency. Carry over 10Hz as
an explicit conditional choice, not independently bound Table4 timing.
dual half hold125µs. Exactly one injection cycle, 400 full periods
per condition. A zero injection comparator at each speed is retained.
Nominal source R=.64Ω, Ld=Lq=5.5mH, ψ=.142 Wb, p=4. Nominal q reference
3/(1.5pψ)=3.5211A under ideal torque, no losses. Actual bus unknown;
source 380V rated is not DC-link voltage. Required commanded voltage
is diagnostic only. Inverse **nominal ZOH oracle** constructs the
stationary hold to hit the prescribed endpoint, not a measured
voltage or deployable controller/inverter.

Use existing native OEAL stationary held voltage projection, 8 RK4
substeps per half interval vs exact analytic SPMSM local held model.
Observe both half endpoints. Compare analytic Jacobian wrt log/relative
R,L,ψ under fixed measured state/voltage with central finite difference.
SVD rank tolerance 1e-8 relative to largest singular value, not a
universal identifiability theorem or author estimator convergence.
With zero injection full-period endpoint repeated gives rank2; the
ideal half-interval within held rotating voltage gives rank3 but very
poor conditioning (κ73,373/9,039/2,557). With .5A injection dual κ
132.22/394.96/758.70 and full κ132.22/395.34/793.88. Relative
conditioning worsens with speed, but absolute normalized column
sensitivities need not all decrease; source back-EMF dominance is an
explanation, not separately measured SNR. Gate variants both half
phase magnitudes > |i|sin(ωT) or |i|sin(ωH), source threshold aperture
unknown: injected accepted counts349/241/63 vs369/302/184 out of400
respectively. No inference of actual ADC or PWM transition epoch.

Predict same local native hold with the exact Table4 reported
parameter triples, no fitting or new FFRLS. Conditional half RMS
residual .01693/.03897/.17954 A; nominal analytic/native defect
<9.2e-9A. The Table4 estimates came from hardware under differing
physical conditions; this residual is against our nominal oracle,
not author measurement/identification quality. No original compensated
voltage, inverter switching, controller or author FFRLS implementation
reproduction, independent hardware or full scientific acceptance.
