# pi_unsaturated: engineer transcription, not original paper

Source: OEAL src/oeal/current_control.py at ad349ed97dbed0ace7a325e5a1e199d1baa8a814, current_control_step. This is an independently authored transcription of the linear, unsaturated part of the repository controller, not a paper or a new physical result.

Single q axis. Integrate first, add proportional and externally supplied feedforward. Limits and back-calculation inactive; external fixed step only, no plant.

error = reference - measured [A]
integral_next = integral + ki * period_s * error [V]
command = kp * error + integral_next + feedforward [V]
