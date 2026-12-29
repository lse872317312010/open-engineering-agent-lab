# Le Tien IROS 2008 held measured-speed observer projection
DOI 10.1109/IROS.2008.4651049; exact PDF SHA256 1e30d6505df0dcaf8c68d7fefc80a8f96ff0a5275c1636b6f4a429b9a044646f, Eq1/5/6/7/8, Table I. Independent derived transcription. fhat=L*J*(what-w), what'=(u_m-tau_am-fhat)/J. Normalize torque by fixed reference 1 Nm; z=L*J*what / (1 Nm), m=L*J*w/(1 Nm), net=(u_m-tau_am)/(1 Nm). Hold measured w and actual net torque each tick. Exact step with gain=1-exp(-L*h), old state output.
friction_norm = z-m
z_next = z + gain*(m+net-z)
Adapter must supply full observed joint torque including viscous transmission when source Eq22 requires it; actual net applied motor torque is not necessarily command. Neglecting damping produces an observable bias. The sampled hold model does not inherit continuous passivity proof; Eq18 source literal lacks cross term from direct Eq16 differentiation, corrected square remains nonpositive for Coulomb-viscous law. No hardware or multi-axis claim.
