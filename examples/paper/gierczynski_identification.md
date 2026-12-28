Gierczyński et al., Energies 17(23), 6096, DOI 10.3390/en17236096.
https://www.mdpi.com/1996-1073/17/23/6096
Supplement: https://www.mdpi.com/article/10.3390/en17236096/s1
Independent transcription and derivation, not a verbatim publisher text.
The rotating steady-state voltage equations (Eq. 3a,b) contain resistance and speed-dependent cross terms. At constant dq current the flux derivatives vanish. Electrical speed must be nonzero.
Direct d flux: dflux=(uq-R*iq)/omega.
Direct q flux: qflux=(R*id-ud)/omega.
Torque (Eq. 4): torque=1.5*p*(dflux*iq-qflux*id).
The original four quadrant worksheets provide measured dq currents/voltages, electrical speed, estimated R, calculated flux/torque and corrected measured torque. The native replay computes flux from raw measured inputs, then compares with the cached workbook calculations. It does not independently verify the voltage instrument, FEM baseline, dynamic trajectory, or the full paper.
The separate holdout uses only immediate same-quadrant neighboring flux samples, nominal 10 A grid, without interpolation across quadrants or outside the measured domain. This is an independent benchmark, not the authors' exact flux surface fitting.
