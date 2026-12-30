# Lisiński/Tarczewski PVVS: source 4 A initial current-step diagnostic

Existing DOI 10.3390/electronics15173814, same CC BY exact 17-page
23,780,557B publisher PDF as the existing frontier replay, SHA pinned.
Strict general paper intake rejects oversize, retained. Render exact
PDF pages 8, 10, 11 with Poppler at 150 dpi and supply these pinned images
locally. No PDF or source images bundled.

    PYTHONPATH=src:. python -m benchmarks.lisinski_pvvs_source_step \
      --pdf /absolute/authorized/article.pdf --pages /absolute/local/pages \
      --output /local/new.json

Previous fixture used +/-2A fixed speed; this distinct condition uses
the explicitly described 4A q-axis initial reference step, first 5ms,
before the source external 2Nm load at 0.6–0.9s. The source Fig3 bus200V,
10kHz switching/sampling, Kpp100, R1.05 ohm, L12.7mH, flux .2544 Wb,
three pole pairs, nominal Jm .0177 and B .014, torque constant 1.14,
speed PI Kp1.48 Ki87.77, current limit4A. The printed Jm unit kg/m²
and Fc .304 Nms/rad for static friction are retained. Only conditional
physically interpreted Jm kg·m², B and zero applied load used here;
effective total rig inertia, initial rotor/observer states, static
friction law and observer implementation unconfirmed. Initial
electrical/mechanical state zero is a disclosed condition, not measured
initial state. The source gains alone do not define its load observer.

For the initial 20 rad/s command the proportional contribution stays
above 27 A in every branch, so zero-initial nonnegative PI integral
would remain saturated at4A before any observer compensation. This is
the bounded source reference step, not a full outer loop. Reuse prior
compiled PVVS candidate/cost implementation. Apply previous issued
stationary voltage with its actual issue-angle transformation
and reproject that hold at the current rotor angle for Euler prediction.
Compare measured-k/predicted-k1 candidate error epochs, nominal and +50%
controller inductance with rederived/frozen candidate gain, plus
nominal rotor-dq hold and wrong immediate actuation (the latter retains
the same two-step selection, deliberately mismatched). All eight
branches integrate50 periods each, native OEAL full PMSM dq RK4 with
8 substeps vs independent stationary-current nonlinear equations and
64-substep RK4, same command sequence and local sampled start state.
Current, speed and angle reference errors are reported separately;
candidate helper max arithmetic residual is the existing mixed scalar
cost/current check, not a dimensional plant metric.

Source Table3/4 reports rise .70ms and overshoot .09/.15A for PVVS.
Rise definition and raw samples unavailable. Our sampled 10–90% rise
bounds are .3–.5ms delayed stationary (linear sample interpolation
~.4152ms), first 90% from command .5–.6ms. Wrong immediate 10–90%
bounds .4–.6ms, interpolation .5153ms. These are explicitly conditional
definitions, not source exact response timing. Nominal measured-k peak
overshoot .6081A vs predicted-k1 zero; +50% rederived predicted-k1
.2669A vs frozen .0208A. Wrong immediate overshoot .1078A is closer to
reported .09A but does not establish the source timing convention.
This preserves contrary branches and missing original raw evidence.
No full speed/load trajectory, source switching ripple,
author Luenberger observer, independent hardware or scientific acceptance.
