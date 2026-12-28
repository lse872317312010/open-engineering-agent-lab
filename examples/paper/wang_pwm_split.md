Wang et al., World Electr. Veh. J. 14(3), 64 (2023), DOI 10.3390/wevj14030064.
https://www.mdpi.com/2032-6653/14/3/64 (section 3.2, Eq22–23; table1, Fig7)
Figure: https://mdpi-res.com/wevj/wevj-14-00064/article_deploy/html/images/wevj-14-00064-g007.png
Independent transcription/interpretation, not author's implementation.
Sort normalized physical upper-leg duties: H>=M>=L. Literal Eq22 common shift high=1:
printed middle Mp=M+1-H; printed low Lp=L+1-H.
Equation 23 width d=Mp-Lp, upper threshold upper=1-d/2, lower threshold lower=Mp-d/2.
Fig7 depicts two intermediate pulses from a band between the two thresholds, and low-leg clamping. Under this gate polarity, the literal band duty is upper-lower=1-Mp. The text and equation do not uniquely determine an implementation. This is a counterexample to that specific literal reading, not a publication erratum.
Independent Figure-inspired low clamp: h=H-L; m=M-L. For carrier c traveling linearly 1→0→1, high is on c<h; middle is on lo<c<hi; low is always off. Choose lo=(h-m)/2 and hi=(h+m)/2. Thus hi-lo=m, nested inside high pulse. This preserves the requested line-to-line average in each half carrier independently when rank and duty are fixed there. It is NOT the paper's Eq23.
The reference table gives phase resistance 0.38 ohm, stator inductance 3.2 mH, magnet linkage 0.145 Wb, two pole pairs, rated voltage 540 V. A synthetic fixture sets DC link 540 V and a 5 kHz triangular carrier; actual bus calibration and exact experimental PWM implementation unavailable.
No deadtime, sampling uncertainty, discrete tick rounding, current controller, load/speed dynamics or verified THD claim. Physical equation witness uses prescribed speed, switched stationary alpha-beta voltage and OEAL PMSM derivative, independently compared to exact held stationary solution.
