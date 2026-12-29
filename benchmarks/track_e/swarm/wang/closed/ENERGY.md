# Independent work balance on the closed runs

Use the same Python environment and variables as in README.md. Run the main
verification first. Keep this auxiliary JSON **outside** OUT so that the main
verifier can check its exact file manifest.

~~~sh
python "$W/energy_check.py" --output "$OUT" --report "$OUT-energy.json"
python "$W/energy_check.py" --output "$OUT" --report "$OUT-energy.json" --verify
~~~

The check reads the existing inner CSVs, the terminal state, and stored parameters.
It verifies the projection and CSV hashes and the clock, with no rerun of the
controller. All energy terms are mechanical and expressed in joules. The plant
has equal d and q inductance. Use the actual q current in
[Wang et al., Eq. 23](https://www.mdpi.com/2076-3417/15/10/5476), including at
the terminal state. The previous torque request and the clipped q reference
can each differ from delivered torque.

OEAL's `joint_energy` gives motor and output kinetic energy plus shaft strain
energy. `joint_terms` supplies the derivative of the elastic strain including the
transmission error. Use 50 µs trapezoids for motor power, viscous and smoothed
Coulomb losses on both axes and shaft damping loss. The 0.1 N·m external load
opposes output rotation from 150 ms. For each interval, multiply that interval's
held load by the average of its two endpoint output speeds. Include the final
interval using the separate terminal record. With this convention,

~~~text
residual = change in stored energy − motor work + losses + output load work
budget   = 1e−6 J + 1e−4 × |change in stored energy|
~~~

The numerical budgets were selected after examining these fixtures. They test for
regressions and gross sign errors. The coarser CSV grid misses some within-tick
variation of the 5 µs integration. Require the absolute residual below or equal to
the budget, nonnegative losses and a residual above ten times the budget when the
load-work sign alone is reversed. Apply the negative test only where load was
actually present. The Fig. 6 guard stops before that event.

| Example | Signed residual, J | Budget, J | Reversed sign, J |
|---|---:|---:|---:|
| compatible_100 | 4.394e−8 | 1.156e−5 | −0.003546 |
| compatible_1500 | −0.000568 | 0.001166 | −0.040004 |

All nine absolute residuals used at most 54.4% of their budgets. Reversing the
load sign exceeded 28 times the budget in all eight loaded runs. This check
shares OEAL's energy and strain definitions and independently integrates the
work terms. It does not establish the fidelity of the paper-to-plant mapping.
