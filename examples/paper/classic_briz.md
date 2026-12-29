# Briz 2000 complex vector PI: independent discrete projection
DOI 10.1109/28.845057; observed source PDF SHA256 4a9eceec77308795d1db86506f5a90f2777018a0abeff42d375c64e1dd56aa10.
Printed Fig9 and Eq9, Table I; original convention q-jd maps to d+jq by constant j multiplication. RL equation in rotating frame has pole -R/L-jw. Continuous compensator integrator has gain Ki+j*w*Kp for zero relocation. Discrete candidate below uses old state voltage, forward Euler integrator and a separately explicit held-command epoch; not the author's unknown implementation clock.
vd = kp*ed + zd
vq = kp*eq + zq
zd_next = zd + period_s*(ki*ed - omega*kp*eq)
zq_next = zq + period_s*(ki*eq + omega*kp*ed)
