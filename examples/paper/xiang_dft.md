# Xiang, Zhou and Wang (2026) · d-axis injection

Engineering transcription and independent diagnostics based on
[Online Parameter Identification for Sensorless PMSM Drives with Inverter Nonlinearity Compensation](https://www.mdpi.com/2079-9292/15/12/2722),
Electronics 15(12), 2722, DOI 10.3390/electronics15122722, MDPI.
The article is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Equations have been rearranged. All generated samples are synthetic.

Use the reduced high-frequency port from Eq. 7, u = R i + L di/dt. Table 1 gives
R = 2 ohm, Ld = Lq = 1.2 mH, four pole pairs, 1.2 Wb, J = 2.8e-6 kg m^2.
Use fixed speed and ideal decoupling throughout each native RK4 step. Retain
the printed flux value. The q voltage required by this idealization is a
simulation quantity, with no claim of bus feasibility or hardware safety.

At 10 kHz sample the 5 V peak, 200 Hz excitation and d current at the same time.
Section 5.1 uses 1,000 samples at 1,000 rpm. Section 5.2 uses 20,000 samples at
300 rpm. Use N samples, k = floor(200 N / 10000), c = cos(2 pi k n/N),
s = sin(2 pi k n/N). For Eqs. 11–13 sum these normalized contributions over
one window, preserving the minus sign of Eq. 11 and a positive-sine comparison.

ur = u*c/count
ui = -u*s/count
ir = i*c/count
ii = -i*s/count
up = u*s/count
ip = i*s/count

Apply Eq. 8 as a complex ratio at the window end, omega = 2 pi 200 rad/s.
Compare with the one-argument arctangents of Eq. 14, including a quadrant test.

den = ir**2 + ii**2
r_est = (ur*ir + ui*ii)/den
l_est = (ui*ir - ur*ii)/(den*omega)

For the arithmetic check of Table 2, use the displayed phase angle, voltage
to current magnitude ratio, resistance and inductance in rad, V/A, ohm and mH.
The alternative test holds the injection for a sample. The applied waveforms,
choice of initial phase, transients and injected noise are independent test cases.
No PWM gate edges, original samples, sensorless observer, trained compensator,
training points, holdout or author implementation are provided by this note.
