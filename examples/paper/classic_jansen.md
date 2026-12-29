# Jansen and Lorenz 1995 ideal high-frequency sequence and heterodyne diagnostic
DOI 10.1109/28.370269, exact publisher PDF SHA256 a65b45673db477028f89ed7462e42df3d7ab91af99f7b11b8cab1fab580f0c34, printed p242 Eq9–16. Independent transcription in stationary d+jq convention (source writes q,d). Effective total high-frequency inductances l_d,l_q in H, V peak, omega electrical carrier rad/s. Host derives all trigonometric features coherently from initial electrical angles, constant electrical speeds and integer tick, fixed 16 kHz acquisition; 500 Hz is the source experimental carrier, other 500–2000 Hz cases are synthetic. The high-frequency lossless approximation neglects resistance, skin effects and rotor dynamics. The ideal filtered output means analytical removal of the positive-sequence double beat, not an implemented LPF or observer. Equal inductances or zero excitation produce zero positional gain; phase is ambiguous modulo pi electrical and the saliency sign requires prior knowledge. The host uses a conservative synthetic speed/carrier bound, not a guarantee of observer operation. No induction slot model, machine-specific data, observer or hardware claim.
l_mean = (l_d+l_q)/2
delta_l = (l_q-l_d)/2
den = l_mean**2-delta_l**2
i0 = voltage*l_mean/(omega*den)
i1 = voltage*delta_l/(omega*den)
i_d = i0*cos_phi+i1*cos_negative
i_q = i0*sin_phi+i1*sin_negative
raw_error = i_q*cos_mix-i_d*sin_mix
expanded_error = i0*sin_fast+i1*sin_error
ideal_filtered_error = i1*sin_error
local_error_gain = 2*i1
