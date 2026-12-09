"""Test direct, rolling and oscillatory current starts on the original coupled switched plant."""

import json
import math
from pathlib import Path

from p7_cycle_plant import CyclePlant
from p9_coupled_bridge import CoupledBridge
from p9_sparse_encoder import FLUX_FIELDS, FluxEncoder, FluxFeedback, ShaftCode
from p9_startup_multiphysics import TickObservations
from p9_startup_switching import LEVELS
from p9_target_controller import _read_upstream
from p9_target_loop import MODEL_ZERO, P, prepare, trial
from p9_tracking_controller import IQ_MAX, EncoderTracking, TorqueMap
from p9_tracking_experiment import EdgeRecorder

from oeal.transforms import clarke, park

PROTOCOL = Path(__file__).with_name("assets") / "p9-pitch-protocol.json"
CONFIG = json.loads(PROTOCOL.read_bytes())
PITCH_FIELDS = (
    "encoder_angle_rad",
    "encoder_speed_rad_s",
    "iq_reference_a",
    "drive_mode",
    "relative_angle_deg",
    "swing_polarity",
    "vd_command_v",
    "vq_command_v",
)
CRUISE = CONFIG["cruise_rad_s"]
ROLL_ENTRY = CONFIG["rolling_initial_rad_s"]


class PitchDrive(EncoderTracking):
    """Inject energy on each half swing, then hand off to the mapped speed controller."""

    def __init__(self, core, tuned, commissioned, direction, strategy):
        super().__init__(core, tuned, commissioned)
        self.sign = direction
        self.strategy = strategy
        self.previous_angle = None
        self.relative = 0.0
        self.polarity = 1
        self.crossed = False
        self.config.update(
            strategy=strategy, crossing_pitch_deg=15, after_crossing_speed_rad_s=direction * CRUISE
        )

    def step(
        self, *, i_abc_a, dc_bus_v, speed_ref_rad_s, encoder_position_rad, encoder_speed_rad_s
    ):
        angle = encoder_position_rad
        speed = encoder_speed_rad_s
        if self.previous_angle is not None:
            self.relative += self.sign * math.remainder(angle - self.previous_angle, math.tau)
        self.previous_angle = angle
        if not self.crossed and self.relative >= math.radians(15):
            self.crossed = True
            self.previous_ref = speed_ref_rad_s
        if self.crossed:
            duty = super().step(
                i_abc_a=i_abc_a,
                dc_bus_v=dc_bus_v,
                speed_ref_rad_s=speed_ref_rad_s,
                encoder_position_rad=angle,
                encoder_speed_rad_s=speed,
            )
            self.diagnostics.update(
                drive_mode="cruise",
                relative_angle_deg=math.degrees(self.relative),
                swing_polarity=0,
            )
            return duty
        if self.strategy == "swing":
            v = self.sign * speed
            threshold = CONFIG["swing_switch_speed_rad_s"]
            if abs(v) > threshold:
                self.polarity = 1 if v > 0 else -1
        iq = self.sign * IQ_MAX * self.polarity
        if self.strategy == "swing" and self.relative < -math.radians(
            CONFIG["swing_reverse_cut_deg"]
        ):
            iq = self.sign * IQ_MAX
        frame = MODEL_ZERO + P * angle
        d, q = park(*clarke(*i_abc_a)[:2], frame)
        vd, vq, duty = self.current_command(d, q, iq, speed, frame, dc_bus_v)
        self.diagnostics = dict(
            encoder_angle_rad=angle,
            encoder_speed_rad_s=speed,
            iq_reference_a=iq,
            drive_mode="swing" if self.strategy == "swing" else "direct",
            relative_angle_deg=math.degrees(self.relative),
            swing_polarity=self.polarity,
            vd_command_v=vd,
            vq_command_v=vq,
        )
        return duty


def drive(table_path, upstream, work, c, strategy, substeps=1, bits=None, horizon=None):
    if strategy not in ("direct", "swing", "rolling") or bits not in (None, 14):
        raise ValueError("unsupported pitch policy or sensor")
    _read_upstream(upstream)
    from motulator.common.model import CarrierComparison

    table, core, tuned = prepare(table_path, work)
    cal = TorqueMap.from_file(table_path)
    ctrl = PitchDrive(core, tuned, cal, c["direction"], strategy)
    if bits == 14:
        ctrl = FluxFeedback(ctrl, FluxEncoder(CyclePlant(table_path, MODEL_ZERO)))
    edges = EdgeRecorder()
    bridge = CoupledBridge(
        CarrierComparison(N=LEVELS, return_complex=False), edges, 25.0, regen_sink=True
    )
    initial = c["direction"] * ROLL_ENTRY if strategy == "rolling" else 0.0

    def profile(_t):
        return (c["direction"] * CRUISE, c["direction"] * c["load_magnitude_nm"])

    rows, rec = trial(
        table,
        upstream,
        core,
        tuned,
        c["key"],
        c["initial_deg"],
        c["load_magnitude_nm"],
        c["direction"],
        strategy,
        substeps,
        work,
        controller_instance=ctrl,
        diagnostic_fields=(*PITCH_FIELDS, *(FLUX_FIELDS if bits == 14 else ())),
        advance_interval=bridge,
        sampled_bus=bridge.sampled_voltage,
        interval_observations=TickObservations(bridge),
        reference_profile=profile,
        encoder_feedback=True,
        encoder_adapter=ShaftCode() if bits == 14 else None,
        horizon_s=CONFIG["pitch_horizon_s"] if horizon is None else horizon,
        initial_speed_rad_s=initial,
    )
    rec.update(
        bridge_summary=bridge.summary(), bridge_config=bridge.config, initial_speed_rad_s=initial
    )
    return rows, rec, edges
