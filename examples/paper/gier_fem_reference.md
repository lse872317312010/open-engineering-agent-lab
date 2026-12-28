Gierczynski et al., Energies 17(23), 6096, DOI 10.3390/en17236096.
https://www.mdpi.com/1996-1073/17/23/6096
Experimental paper reference [17] explicitly supplies FEM maps (Fig1); same motor, Prius Gen4.
Companion reference: https://www.mdpi.com/1996-1073/17/19/4796 (DOI 10.3390/en17194796, File S5).
FEM download: https://www.mdpi.com/article/10.3390/en17194796/s1
Experimental download: https://www.mdpi.com/article/10.3390/en17236096/s1
Independent equations and benchmark, not verbatim publisher text.
In the rotor dq frame, Eq3a reorganized residual fd=ud-R*id+omega*psi_q.
In the rotor dq frame, Eq3b reorganized residual fq=uq-R*iq-omega*psi_d.
Eq3c derivative matrix determinant det=Ldd*Lqq-Ldq*Lqd.
Current derivative d: (Lqq*fd-Ldq*fq)/det.
Current derivative q: (Ldd*fq-Lqd*fd)/det.
Equation 4 torque: 1.5*p*(psi_d*iq-psi_q*id), neglecting iron, magnet and friction losses.
The FEM grids are independent from experimental estimates, not independent physical ground truth. S5 sheet rows specify d-axis current (A), columns specify q-axis current (A). Separate 57x57 grids for flux links, differential inductance, and torque; the symmetric cross-inductance table applies to both off-diagonals. Compare all measured currents at their reported values using bilinear interpolation inside the map only; do not snap nominal current or extrapolate. Report percentage denominators explicitly: full published grid maximum, 250A disk grid maximum, nominal torque 163Nm. Neither source contains the raw dynamic voltage/speed/current trajectory.
Synthetic dynamics: prescribed 550 rpm, 73 mOhm equivalent circuit resistance from identification paper table1, explicit voltage step near -100A,+100A. Differential L maps and bilinear flux maps are separately interpolated; no assumption that they form an exact derivative pair. This bench tests the current equation, not the paper's physical dynamic trajectory or fitted experimental nonlinear model.
