# Duclusaud et al., BAM eRob80:100 actual-data replay

Marc Duclusaud, Grégoire Passault, Vincent Padois, Olivier Ly, Extended Friction
Models for the Physics Simulation of Servo Actuators, ICRA 2025 pp.12091–12097,
DOI 10.1109/ICRA55743.2025.11128640. Exact author arXiv v1
[PDF](https://arxiv.org/pdf/2410.08650v1), not conference VOR bytes.
[Author repository](https://github.com/Rhoban/bam) pinned to commit
64d256bcc513f7883eb467ed7added33d4bfee16, May 13 2025, before conference.
Current Apache-2.0 license at 1a5cd29e45f775d193af74af607fa363a11a8e5d; all six
parameter blob IDs identical in that later tree. Historical source inspected
only as specification, no external script executed, no source code or raw
parameter files redistributed.

The exact author README links [public data](https://drive.google.com/drive/folders/1SwVCcpJko7ZBsmSTuu3G_ZipVQFGZ11N).
Its Identification folder publicly lists eRob80:100 archive, file ID
1ECF-4Ip4EBxxmj8K_4q10nsR8sshtY4Q (Aug 27 2024, 15.3 MB shown).
Normal public download provided exact 16,038,844 bytes SHA256 pinned;
no author checksum was published in listing. Dataset separate license not
confirmed, local research use only. Tar read in memory, no extraction to paths.
60 logs x 6001 samples at 1 ms, 360,060 records of position, speed, desired
position, current, torque demand, enable, timestamp. Logs were already
interpolated by authors, not raw acquisition epochs. Paper Table I has 14.6 kg
while actual archive has 14.92 kg, and paper says roughly 100 logs vs this
published 60. Archive has 15 logs per kp10/25/50/100. Original train/validation
membership and fit hyperparameters not recovered; no new refitting. Each gain
group shown separately, not claimed as author holdout. Recorder maps control to
current feedback, separate from torque_demand; 47,989 disabled samples and
measured-current maximum exceeds nominal ±12 A command clamp. All six model
JSON omit R, use source-code initialization 2 Ω; not proof of R identification.

Independently implement paper-era simulator with the six exact author parameter
sets (arm mass/inertia included, negative gravity per code, default damping 2,
48 V and 12 A constraints). Model M1–M6 use code-faithful nonnegative friction
budget and clipped stopping torque. Native OEAL algorithm compiler cross-checks
1,000 selected actual M6 integration states; all 60 complete six-second traces
per branch. Paper Algorithm1 uses old velocity for position; source simulator
updates speed first. Separate M6 old-velocity run retains this discrepancy.
Paper-style signed viscous term may produce negative budget (diagnostic count,
not executed); M6 printed quadratic expression omits sign gate that code uses.
Discrete speed after friction is never larger in magnitude than free step;
positive instantaneous torque×old-velocity is separately counted, not falsely
claimed as continuous passivity proof.

Paper-era fit simulates position control, not measured current playback;
evaluate both and separately the incorrect demand-as-current port.
Result is an independent simulation of actual published-data goals, not
the exact author published train/validation or independent hardware result.
No author code execution, no current hardware operation, no 2R validation.

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_bam_erob /absolute/source > result.json
OEAL_BAM_EROB_SOURCE=/absolute/source PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_frontier_bam_erob.py
```
