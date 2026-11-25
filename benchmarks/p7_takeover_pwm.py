"""Initialize the existing motulator delay with an optional PWM duty."""

import numpy as np
from motulator.common.model import CarrierComparison


class TakeoverPWM(CarrierComparison):
    def __init__(self, delay_samples, preload_duties=None, *, cycles_per_sample=1, deadtime_s=0.0):
        if type(cycles_per_sample) is not int or cycles_per_sample < 1:
            raise ValueError("carrier cycles per control sample must be a positive integer")
        self.cycles_per_sample = cycles_per_sample
        self.preload_duties = preload_duties
        super().__init__(delay=2 * delay_samples * cycles_per_sample,
                         single_update=True, t_d=deadtime_s)

    def initial_command(self, command):
        if self.preload_duties is None:
            return super().initial_command(command)
        return np.asarray(self.preload_duties)

    def __call__(self, sample_period, command):
        cycle = super().__call__
        if self.cycles_per_sample == 1:
            return cycle(sample_period, command)
        period = sample_period / self.cycles_per_sample
        parts = [cycle(period, command) for _ in range(self.cycles_per_sample)]
        return np.concatenate([part[0] for part in parts]), np.concatenate(
            [part[1] for part in parts])
