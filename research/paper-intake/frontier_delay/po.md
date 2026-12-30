# Complex delay audit

Pozo Fortunić, Yildirim and Haddadin, doi:10.48550/arXiv.2608.14937.
Only https://arxiv.org/pdf/2608.14937v1 (14 Aug 2026), pp.2–4,6,8–9.
Reviewer real-axis expansions. Offsets point into this note, not the preprint.
Synthetic 20 kHz clock. No transfer to the joint or claim about the prototype.

Eqs.(4)–(6),(14)–(20). x_ab=x_dq exp(j theta_e), r=exp(-j omega_e h).
ar+j ai=a*r, br+j bi=b*r. rr+j ri maps a previous dq command vd+j vq
to the current start frame. The host selects the EMF branch ed+j eq in volts.
Under constant speed rr+j ri=r if inverse Park uses the command-time angle.

    ud = rr*vd-ri*vq-ed
    uq = rr*vq+ri*vd-eq
    nd = ar*id0-ai*iq0+br*ud-bi*uq
    nq = ar*iq0+ai*id0+br*uq+bi*ud

Eqs.(22)–(26). Controller error is reference minus measured current.
P=pr+j pi (V/A) and Z=zr+j zi are host hypotheses, not a resolved reading.
The feedback voltage does not include feedforward (21) or clipping.
Use old error and raw feedback state. No anti-windup is inferred.

    error_d = de
    error_q = qe
    xd = de-zr*ld+zi*lq
    xq = qe-zr*lq-zi*ld
    fd = pd+pr*xd-pi*xq
    fq = pq+pr*xq+pi*xd

Scalar dimensional witness, zero speed: g=b*r*r, k dimensionless.
Direct substitution of (24) into (23) is deliberately tested for rejection.

    twice = k/(g*g)
