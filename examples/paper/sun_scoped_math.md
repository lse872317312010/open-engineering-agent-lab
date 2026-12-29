# Sun 2025 exact-source scoped mathematical transcription
DOI 10.1109/TIE.2025.3552258. Final issue pages 9866–9875.
Exact personally authorized publisher PDF SHA256 9e562b6b8589a6cb19a5e3810696e619e611f8c278230b65d8c9c73399258d17.
Independent technical transcription only; the existing source-blocked survey and plant fixtures are not this paper.
Eq14 p9868 scalar per axis: time step h=100us at reported 10kHz, error estimation minus measured current. Source Eq13/16 with selected discrete pole 0.5 yields w0=5000rad/s, beta1=10000/s, beta2=25e6/s^2. Current and total disturbance estimates use old states.
err = ihat-measured_i
i_next = ihat+h*(fhat+alpha*voltage-beta1*err)
f_next = fhat-h*beta2*err
Fig2 p9868 alternative diagram sign: negative h*alpha block entering a plus summer, unlike Eq14 and Fig1. Keep as alternative; reversing voltage input polarity restores arithmetic equivalence but actual port unconfirmed.
i_next_fig = ihat+h*(fhat-alpha*voltage-beta1*err)
Eq19 p9869 conditioned on caller-supplied future target, current and disturbance predictions. No claim about author computation or actual application timing identity.
u_next = (i_target-i_pred)/(alpha*h)-f_pred/alpha
Eq26 p9870 unscaled cosine/negative sine rows multiplied by 2 and measured three-phase signs; host supplies trigonometric values and sign convention (+ for i=0). Not the standard 2/3 scaled Park transform.
wd = 2*(ca*sa+cb*sb+cc*sc)
wq = -2*(ta*sa+tb*sb+tc*sc)
Eq31 with Fig4 p9870: high-pass residual sign defined as input minus low-pass output; only conditional nonzero wd. Eq32 adds same assumed scalar in both axes, a host hypothesis because Eq25 denotes independent d and q quantities. No source LPF coefficient, division guard or limit is supplied.
v_est = (lowpass_d-u_observed_d)/wd
ud_comp = ud_ref+wd*v_est
uq_comp = uq_ref+wq*v_est
