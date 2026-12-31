# Ichikawa classic 3.3 scheduled-gain observer-coordinate identity

DOI10.1109/TIE.2006.870875, exact institutional journal copy 10 pages,
274133 bytes SHA3663a8ca10c4205bcb190a5ce27801d8eaab63f96e0fc63b595a482e44ebd998.
University repository https://nagoya.repo.nii.ac.jp/record/7900/files/doki.pdf;
restored authorized user Library copy, no new external fetch. Redistribution
permission not established. No source PDF, figure or raw waveform emitted.
Printed pp365–366 Eqs4–11, Fig5 p369 and TableII p368. Fig5 source speed
500→1000→500 rpm, 2 pole pairs, 200µs identification/sampling clock.
Use separate ideal linear 2s up/down ramps (250rpm/s conditional reading
from prior Fig5 source display; not measured trajectory). No repetition
of prior pure time-delay, RLS, parameter or graph fitting experiments.

Eq9 gives a=νωe, b=ωe; for SPM with constant Ld=Lq, G=aLd I. Eq10
takes xi=ehat+Gi and differentiates with fixed G. Under continuous
speed scheduling the chain rule adds Gdot i; a discrete gain update
instead requires remapping xi at the boundary, xi_new=xi_old+ΔG*i.
Eq11 literal without added term is not globally coordinate-equivalent
for that continuous assumption. Author implementation, gain update
schedule, chosen ν, exact currents, Ld/KE/observer state unavailable;
no claim of author's coding or published model error. Exactly at
constant speed the missing term is zero. Literal signed-speed Eq9
has real pole −νω; negative speed gives positive real pole, zero
speed no strict damping, conditional magnitude-based damping is a
separate algebra hypothesis, not an original reverse-speed experiment.

Use prescribed normalized rotating d current basis, not author injected
current. The source SPM linear model gives v=R i+L i_dot+e. Substitution
in Eq7 gives ehat_dot=(-a+jω)ehat+a e. With e=jωψ exp(jθ), the PM
quadrature normalized by ψ obeys z_dot=-a z+aω; speed variation
in actual e includes ωdot ψ, which is absent from the constant-speed
SPM autonomous EEMF equation (Eq6). Thus even direct observer has a
conditional amplitude lag; no angle or voltage error inferred without
actual ψ/current ratio.

The separate xi current basis is normalized by Ld*Id, with arbitrary
nonzero unit d direction. Correct rotating-frame current basis
xi_dot=-a(xi-a)+a_dot, literal xi_dot=-a(xi-a); physical current-basis
observer output xi-a is zero for chain-rule-complete coordinate.
Independent scalar difference ODE y_dot=-a y-a_dot, with zero initial
condition. These linear superposition bases are not actual motor current
or measured EMF. Use ν=.25/1/2 solely as sensitivity values, not source
gain. Native OEAL RK4 vs independent integrating-factor Gauss8 local
reference at source clock and half-clock; zero initial transient imposed
at beginning of each ramp. At a gain update the normalized no-remap
jump equals −Δa; exact remap removes this instantaneous basis jump.
No actual discrete observer, gain selection, RLS or motor integration,
no source curve matching, observer/full source/hardware acceptance.
