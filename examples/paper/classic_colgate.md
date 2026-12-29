# Colgate/Brown sampled virtual-wall impedance
DOI 10.1109/ROBOT.1994.351077, exact original PDF SHA256 7d49a321b762d768ce32530d3a62813fcbbdb9b18e31ae7631dbcf0d050c0ee2; source Eq2–4 independent transcription. Virtual linear wall inside-contact: controller uses backward sampled position difference with ideal hold. Normalize physical torque by 1 Nm and treat angle radians as dimensionless. k is normalized stiffness, B/b are normalized damping in seconds, period in seconds. Host computes abs_b_virtual coherently from B; strict margin >0 is source passivity condition, not isolated stability criterion, and equals 0 at boundary.
velocity = (angle-prev)/period_s
torque_norm = -k*angle - B*velocity
margin = b - k*period_s/2 - abs_b_virtual
angle_next = angle
The period 1ms or 10ms is source sampling setting; mass, operator, quantization, filtering, unilateral contact, physical hardware not simulated in this generated static gate. No safety or whole-paper claim.
