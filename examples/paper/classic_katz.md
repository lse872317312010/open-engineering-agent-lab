# Katz 2018, Appendix C discrete PI: independent source transcriptions
MIT S.M. thesis, Appendix C pp.98–104, source exact SHA be6bf4780645b138c1a32fda45fb207ce1546ded4b8f7e6d3d7f326ea47ad8d1.
For ideal scalar RL, a=exp(-R*T/L), b=(1-a)/R. Paper equation C.2 yields old-state PI formulation; C.3 printed example C-like update accumulates integral before voltage output. Both orderings are modeled separately; the actual deployed firmware ordering is not inferred.
integral_next = integral + kp*ki*error
voltage = kp*error + integral
voltage = kp*error + integral_next
An independent exact equivalent new-state gain pair is ki_new=(1-a)/a and kp_new=a*kp_old. The C.4 example sets R=0.5 ohm, L=0.001 H, T=0.00005 s, wc=pi/10 rad/sample. No author code reproduced or hardware claim. C.5 approximate loop gain kc=R*wc/(1-a); exact magnitude crossover replaces wc with 2*sin(wc/2). Saturation is discussed in C.3; this generated comparison is deliberately unconstrained and checks actual command bound under a 1A step, not deployed clamp behavior.
