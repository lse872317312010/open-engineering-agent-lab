# Xiang Zhang et al., Energies 13(6), 1458 (2020)
DOI 10.3390/en13061458. Publisher CC BY 4.0, 2020-03-20, 17 pages.
Original source PDF SHA-256 17a7e9c617c7c28e1fd070e8bc7ddbdc456bf00ef556a3689c4129e10c50907e.
This is an independently reviewed mathematical transcription, not the PDF.

Page 4 Eq.8: a fixed speed, nonsalient rotor frame with command issued at k-2,
transformed at its issue angle and physically held stationary over [k-1,k].
A = exp(-R*T/L-j*w*T)
B = exp(-j*2*w*T)*(1-exp(-R*T/L))/R
C = -j*w*psi*(1-A)/(R+j*w*L)
i[k] = A*i[k-1] + B*v[k-2] + C

Page 4 Eq.10: constant speed and matched coefficients; v is the feedback word
without independently added EMF compensation. With p=Ahat,
g=K*exp(j*2*w*T), h=-g*p and e=r-i:
e_d = r_d - i_d
e_q = r_q - i_q
u_d = old_u_d + gr*e_d - gi*e_q + hr*old_e_d - hi*old_e_q
u_q = old_u_q + gi*e_d + gr*e_q + hi*old_e_d + hr*old_e_q

Page 6 Eq.20 and Fig.2: printed Eq.20 scalar terms omit the complex j, but
Fig.2 explicitly shows jc and jz2 on compensation branch (q direction).
ESO gains alpha/beta/delta and firmware timing are unspecified; no ESO model
is claimed. Constant exact discrete C cancellation is an explicit offline
nominal-fixture assumption, not the authors' ESO.

Page 7 Eq.25: with total disturbance canceled, nominal parameters, consistent
delay, and matched initial conditions, q and d decouple:
i[k] = i[k-1] + g0*(r[k-2]-i[k-2])
g0 = K*(1-exp(-R*T/L))/R

Page 8 Table 1: R=.17 ohm, Ld=Lq=.00352 H, flux=.091 Wb, p=1,
inertia=.011 kg m^2, Vdc=300 V, switching 2500 Hz simulation, 5000 Hz experiment.
Section 4 p10: clamped 6000/12000 rpm, gains 500*pi*L and 1000*pi*L.
q reference 0,-6,-12,-6,0 A at 20,70,120,170 ms. Zero d reference is a
fixture from displayed near-zero d traces. Replay stated experimental
reference protocol only in fixed-speed averaged nominal-cancellation model.
No source raw current/voltage/angle/delay/ESO data.
