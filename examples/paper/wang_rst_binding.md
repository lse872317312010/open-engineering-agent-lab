# Wang exact decoupling RST, independent transcription/derivation
Source: DOI 10.1631/FITEE.1601390, pp. 574–575, Eqs. 15–23, Fig. 7, Table 1.
This is an independent mathematical reconstruction, not the publisher PDF. Eq.19's factor (1-t*x) cancels between numerator and denominator, x=z^-1. A prior extraction dropped the denominator factor. The reduced reference transfer is (1-p)^3*x^2/(1-p*x)^3.
Let a=exp(-Rs*h/L-j*w*h) and b=(1-exp(-Rs*h/L))/Rs*exp(-2*j*w*h). At fixed speed the desired characteristic P=(1-t*x)*(1-p*x)^3. Algebra matches (1-a*x)*S+b*x^2*R=P, S=(1-x)*(1+s1*x+s2*x^2); s1=1+a-t-3*p, s2=t*p^3/a, r0=(3*p^2+3*t*p-s2+s1+a*(s1-1))/b, r1=(-p^3-3*t*p^2+s2+a*(s2-s1))/b. T=(r0+r1)*(1-t*x)/(1-t). Design 1 t=a; design 2 t=exp(-Rs*h/L).
Real axis: real(T0*r[k]+T1*r[k-1]-R0*i[k]-R1*i[k-1]-S1*u[k-1]-S2*u[k-2]-S3*u[k-3]).
Imaginary axis: imag(T0*r[k]+T1*r[k-1]-R0*i[k]-R1*i[k-1]-S1*u[k-1]-S2*u[k-2]-S3*u[k-3]).
Atomic old-state update: after calculating both components, store current reference, measured current, u[k], old u[k-1], old u[k-2] into the corresponding histories.
Native simulation fixture: fixed electrical speed, exact stationary hold phase, one full sample computation delay. Independent equilibrium feed-forward cancels the PM EMF affine term; this does not claim the paper's disturbance rejection/anti-windup tests. Synthetic DC bus and synthetic step timing, not measured hardware. Reject before accepting any saturated sample; no anti-windup claim.
