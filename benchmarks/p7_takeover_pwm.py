"""Initialize the existing motulator delay with an optional PWM duty."""

import numpy as np
from motulator.common.model import CarrierComparison


class TakeoverPWM(CarrierComparison):
    def __init__(self, delay_samples, preload_duties=None):
        self.preload_duties = preload_duties
        super().__init__(delay=2 * delay_samples, single_update=True, t_d=0)

    def initial_command(self, command):
        if self.preload_duties is None:
            return super().initial_command(command)
        return np.asarray(self.preload_duties)
