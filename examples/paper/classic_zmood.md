# Zmood/Holmes stationary PR exact held-error projection
DOI 10.1109/TPEL.2003.810852; source author PDF SHA256 b3bd83b4040d0365fec30c6e0639ee3ff6f18f476f517ad80fe70dc6a874221d, Eq4/7, Fig7, Table I. Independent derived transcription. For ideal resonant term Eq7 2*Ki*s/(s^2+w0^2), state x1'=x2, x2'=error-w0^2*x1. Define z1=w0^2*x1 and z2=w0*x2 in ampere, w0=2*pi*50 rad/s. Under held error e over period h, cos_step=cos(w0*h), sin_step=sin(w0*h). The old-state commanded voltage equals kp*e+kr*z2, where kp=Vdc*0.1, kr=Vdc*2*10/w0. The half-sum normalization is a separate gain hypothesis. This is discrete hold projection, not original analog or actual 1kHz PWM.
voltage = kp*e + kr*z2
z1_next = e + cos_step*(z1-e) + sin_step*z2
z2_next = cos_step*z2 - sin_step*(z1-e)
Source Fig7 feedback low-pass may cause distinct actual and sensed currents; source tau not stated. No saturation, source timing or hardware acceptance.
