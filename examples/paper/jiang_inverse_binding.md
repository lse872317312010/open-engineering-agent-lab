# Jiang successive frozen-frame current inverse: independent correction
Source: DOI 10.3390/machines13110995, Eqs. (8)–(12), Table 1. Independent derivation, not publisher transcription of the full work.
Given synchronized current i=(id,iq) at k+1, desired current at k+2 rotated into frame k+1 is target=(td,tq). Eqs. (8)–(10) use the frozen-frame Euler increment and rotate the end state into the subsequent frame.
d-axis inverse of Eq. (8): ud=Rs*id+Ld*(td-id)/h+ed.
q-axis corrected inverse of Eq. (8): uq=Rs*iq+Lq*(tq-iq)/h+eq. Printed Eq. (12) uses Rs*id instead; the difference in predicted q current is h*Rs*(id-iq)/Lq before rotation. If id=iq the discrepancy is hidden.
The supplied ed,eq are components of psi*(exp(j*delta)-1)/h. The correction is algebraically exact only for the paper's frozen-frame Euler predictor, not a full physically exact rotating IPMSM model. The native PMSM comparison is a separate numerical probe; no full paper or closed-loop acceptance.
