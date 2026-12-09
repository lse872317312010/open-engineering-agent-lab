"""Reproduce the signed, fixed-PI OEAL FOC actuation-delay A/B sweep."""

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np

from oeal.foc_io import run_foc

DELAYS_US = (0, 5, 25, 50)
SUBSTEPS_US = (5, 2.5)
TUNE_HZ = 2000
MAX_FINE_COARSE_A = 2e-6
MAX_MIRROR_A = 2e-9


def sweep(output: Path) -> dict:
    source = Path(__file__).resolve().parents[1] / 'examples/foc_step.json'
    baseline = json.loads(source.read_text(encoding='utf-8'))
    cases = {}
    rows = []
    for delay in DELAYS_US:
        for sign in (1, -1):
            for dt in SUBSTEPS_US:
                group = output / f'delay-{delay}us' / ('pos' if sign > 0 else 'neg') / f'dt-{dt}us'
                group.mkdir(parents=True, exist_ok=True)
                config = baseline | {
                    'actuation_delay_s': delay / 1e6,
                    'control': baseline['control'] | {
                        'iq_reference_a': sign,
                        'integration_step_s': dt / 1e6,
                        'bandwidth_per_s': 2 * math.pi * TUNE_HZ,
                    },
                }
                path = group / 'config.json'
                path.write_text(json.dumps(config, indent=2) + '\n', encoding='utf-8')
                trace, report = run_foc(path, group)
                cases[delay, sign, dt] = np.loadtxt(trace, delimiter=',', skiprows=1)
                summary = json.loads(report.read_text(encoding='utf-8'))
                rows.append({
                    'delay_us': delay, 'target_a': sign, 'integration_max_step_us': dt,
                    **summary['metrics'],
                    'trace_sha256': summary['run_metadata']['trace_sha256'],
                    'config_sha256': summary['run_metadata']['config_sha256'],
                })
    coarse, fine = SUBSTEPS_US
    reject_saturation = all(
        r['voltage_violation_count'] == 0 and r['saturation_duration_s'] == 0 for r in rows
    )
    max_current_delta = max(float(np.max(np.abs(
        cases[d, s, coarse][:, 1:3] - cases[d, s, fine][:, 1:3]
    ))) for d in DELAYS_US for s in (1, -1))
    max_mirror_delta = max(float(np.max(np.abs(
        cases[d, 1, fine][:, 1:3] - cases[d, -1, fine][:, 1:3] * [1, -1]
    ))) for d in DELAYS_US)
    result = {
        'evidence_level': 'model_simulated',
        'pi_design_frequency_hz_not_measured_bandwidth': TUNE_HZ,
        'all_cases_unsaturated': reject_saturation,
        'max_current_delta_fine_vs_coarse_a': max_current_delta,
        'max_signed_mirror_delta_a': max_mirror_delta,
        'acceptance_thresholds_a': {
            'fine_coarse': MAX_FINE_COARSE_A, 'mirror': MAX_MIRROR_A,
        },
        'experiment_integrity_passed': (
            reject_saturation and max_current_delta <= MAX_FINE_COARSE_A
            and max_mirror_delta <= MAX_MIRROR_A
        ),
        'limitations': (
            'Synthetic motor, ideal average inverter, one fixed PI, no PWM edges, no measured '
            'delay or frequency-response bandwidth. Step metrics are from the 20 kHz samples.'
        ),
    }
    with (output / 'matrix.csv').open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (output / 'summary.json').write_text(
        json.dumps(result, indent=2, allow_nan=False) + '\n', encoding='utf-8',
    )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = sweep(args.output)
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result['experiment_integrity_passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
