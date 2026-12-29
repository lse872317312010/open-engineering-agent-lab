# Han 2009 discrete ESO linear gain candidate
DOI 10.1109/TIE.2008.2011621; exact PDF SHA256 998033a7bb6c45cc25f52f9181d655ad678179b810473bfd318934c42c282e51, Eq22 and Eq24. Independent transcription. Generic position normalized to unit reference displacement; z1 dimensionless, z2 1/s, z3 1/s^2. Net input acc=b0*u in normalized acceleration units; e=z1-y, y measured position. Source linear gains beta1=1, beta2=1/(3h), beta3=2/(64h^2), parameters applied as discrete gains rather than continuous multiplied by h. Synthetic fixed h=.002s only, no motor/FOC or source numeric experiment claim. Explicit old-state updates, output old estimated disturbance.
error = z1-y
z1_next = z1 + period_s*z2 - beta1*error
z2_next = z2 + period_s*(z3+acc) - beta2*error
z3_next = z3 - beta3*error
disturbance = z3
Han Eq11 tracking differentiator literal d=h0*r0^2 vs dimensionally consistent alternative h0^2*r0 remains a separate unresolved source interpretation. This specification is only the linear ESO component, not the full source ADRC or tracking differentiator.
