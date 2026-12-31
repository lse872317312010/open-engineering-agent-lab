# Qu Fig12 constant-speed position criterion (conditional)

Existing paper DOI 10.3390/s26041244, Sensors 2026 26(4):1244, exact 15-page
publisher PDF, 4,178,929 bytes, SHA-256
`439fe7f6db8f83e51c4bb6d3ff079aa3869cf488d58a46b757bfddc7097299d7`.
Only local authorized exact PDF text is read. Page 9 §4.2 describes velocity
feedforward as differentiating the position command; extracted Fig9 caption
has no gain normalization, and its graphical block labels are not audited.
Page 11 §5 reports zero position tracking error in the constant-speed segment
with a coefficient 0.25; actual Fig12 command, normalization, load and data
are absent. Page 12 §6 separately reports 200 motor rpm, approximately 2.4691
load rpm, used here **only as a declared diagnostic operating point**, not
Fig12 input. Source Table 1: Jm=7.17e-5 kg m², Jl=7.31 kg m², Ks=50000
Nm/rad, ratio 81, Kt=1.6 Nm/A, position gain 32, velocity gains 20/80,
complementary filter time constant 0.1 s, ode3 step 1/16000 s.

The prior Fig6 benchmark checks gain/coordinate hypotheses and found source
LESO relative-degree ambiguity. It is preserved, not rerun or amended. The
current gate reuses its independently expanded matrix and existing native
`joint_rhs`/`rk4`; no new core solver. A rigid constant-speed reference defines
relative rotor and load positions/velocities. The complementary feedback
(Eqs5/6) converges to load position in a consistent coordinate. At relative
equilibrium the velocity PI integrator requires velocity error zero, hence
`e_ss=(1-k_eff)*omega_control/Kp`, with physical load angle error
`e_ss/(scale*N)`. A constant load introduces shaft deflection `tauL/Ks` and
motor torque `tauL/N`, not an extra position offset in the fully blended
steady state. The source physical current-to-torque versus direct torque PI
output, and rotor versus output controller frames, remain separate hypotheses.

Native start is already at the rigid reference speed, relative displacement,
LP state and PI state zero. Unknown friction, backlash, angle error and LESO
are excluded; not a source transient or full DOB/servo reproduction. For each
stable branch 2 s native RK4 with source-size time step, plus two half-grid
constant-load probes, is compared to independently derived affine matrix
exponential and analytical equilibrium. Heterogeneous max state errors are
numerical parity diagnostics, not physical norms. The source-size ode3
stability polynomial is an admission check on this conditional linear model,
not a recreation of author ode3. Continuous unstable rotor-coordinate
branches and their step-radius failures are rejected with zero ticks, not
interpreted as author instability.

The literal same-coordinate 0.25 does not eliminate steady constant-speed
error; unity does in this model. At 200 motor rpm, no feedforward error
0.0080802280 rad load side, literal 0.25 gives 0.0060601710 rad; inconsistent
rotor feedforward into output speed port gives effective 20.25 and opposite
signed −0.1555443894 rad. An unknown scaling of four would map printed .25
to unity, but **not evidence** for such scaling. The inverse-ratio attenuation
is a separate counterexample, not a plausible author mapping. The two
conditional gain units and load sensitivity do not resolve Fig12. Report
retains nonzero errors, negative branches and both grid results. No claim
of source error, exact Fig12 match, 84.4% LESO vibration reproduction, original
scientific acceptance, or independent hardware validation.

```
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. python -m benchmarks.qu_source_feedforward \
  --pdf /authorized/exact.pdf --output /canonical/fresh-private-result.json
OEAL_QU_FEEDFORWARD_PDF=/authorized/exact.pdf OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:. \
  python -m unittest discover -s tests -p test_qu_source_feedforward.py
```

The source guard requires exact PDF identity and verifies pinned native/core
and preceding independent mechanical matrix code. Fresh canonical output outside source directory only; atomic same-parent
no-follow staging and exclusive link, no overwrite. `--verify-only` recomputes
and compares an exact existing regular output, never rewrites it.
Optional SciPy is required for native/reference execution; source-only and
analytical tests run without SciPy. Use one BLAS thread for the recorded
numerical receipt; no cross-version byte equality guarantee.

The filesystem identity checks assume a trusted operator-local, nonconcurrent
workspace; descriptor anchoring prevents symlink redirection, partial writes
and overwrite, but does not claim adversarial concurrent directory-renaming
proof. A precisely timed post-check rename can move the complete publication
with the anchored parent. Verify-only compares the opened regular inode and
is not a guarantee against concurrent external replacement of the public path.
