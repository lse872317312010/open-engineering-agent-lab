# Fang and Chen 2024, MFCC recurrence
DOI 10.3390/en17112649; CC BY 4.0 publisher version:
https://www.mdpi.com/1996-1073/17/11/2649
This is a derived real-coordinate transcription of equations 12 and 13, not full text.
Equation 13 error: measured current minus stored prediction.
Equation 13 prediction: rotate measured current by 1-j*wT; add g times previous voltage; subtract g times old disturbance and beta1 times prediction error.
Equation 13 disturbance update: old disturbance minus beta2 times prediction error.
Equation 12 command: subtract rotated new predicted current from reference, divide by g, then add the new disturbance.
g is controller reciprocal inductance times sample period; here g=100us/9mH, wT=.05, P1 gains from Table 2. These are illustrative normalized choices, not the complete original Table 2 operating point.
