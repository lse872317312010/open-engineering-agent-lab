"""Source-bound classic Eq. 5 / 7 positive-sliding scalar projection.

Host sample selection is explicit; this is not a delay solver.
"""
import json
import math
from numbers import Real
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.paper_source import ingest_source, read_json, validate_anchors

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "paper"
PERIOD_S = .001
LAGS = (0, 3, 4, 5, 6, 7, 8, 9)
NAME = "classic_armstrong_delay"


def load():
    source = ingest_source(
        EXAMPLES / f"{NAME}.md",
        citation="Armstrong et al. 1994, printed pp1094,1096, derived transcription",
        source_kind="transcription",
    )
    spec = read_json(EXAMPLES / f"{NAME}.json")
    model = compile_model(spec, source)
    if spec["period_s"] != PERIOD_S:
        raise ValueError("Armstrong fixture clock mismatch")
    equations = spec["equations"]
    excerpts = validate_anchors(source, (eq["anchor"] for eq in equations))
    if excerpts != [f"{eq['name']} = {eq['expr']}" for eq in equations]:
        raise ValueError("Armstrong equation differs from transcription")
    return model


def _real(value):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError("expected real scalar SI numeric quantity")
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError("expected finite scalar") from exc
    if not math.isfinite(result):
        raise ValueError("expected finite scalar")
    return result


def features(*, history, tick, delay_ticks, period_s, fc, fs, vs, fv):
    """Validate a complete sample window. Negative tick labels may supply prehistory.

    Values are (integer epoch, velocity_m_s); no interpolation or silent clamping.
    Input is a snapshot: this algebraic component never advances or owns history.
    """
    if _real(period_s) != PERIOD_S:
        raise ValueError("Armstrong fixture clock mismatch")
    if type(tick) is not int or tick < 0:
        raise ValueError("nonnegative integer current tick required")
    if type(delay_ticks) is not int or delay_ticks not in LAGS:
        raise ValueError("delay must be exact 3–9 clock ticks, or zero comparison")
    if not isinstance(history, (tuple, list)) or len(history) != delay_ticks + 1:
        raise ValueError("complete contiguous historical window required")
    samples = []
    for expected, item in zip(range(tick - delay_ticks, tick + 1), history, strict=True):
        if not isinstance(item, (tuple, list)) or len(item) != 2:
            raise ValueError("historical timestamp and velocity required")
        epoch, velocity = item
        if type(epoch) is not int or epoch != expected:
            raise ValueError("history gap, overlap, stale or future timestamp")
        v = _real(velocity)
        if not 0 < v <= .5:
            raise ValueError("outside positive sampled sliding fixture")
        samples.append(v)
    fc, fs, vs, fv = map(_real, (fc, fs, vs, fv))
    # Explicit engineering fixture domain, not universal material/model restrictions.
    if not (0 <= fc <= fs <= 1000 and 1e-6 <= vs <= .5 and 0 <= fv <= 1000):
        raise ValueError("outside synthetic coefficient fixture")
    return dict(fc=fc, fs=fs, vs=vs, fv=fv, v_delayed=samples[0], v_current=samples[-1])


def project(model, **kwargs):
    """Call the common compiler after checking the caller's measured sample window."""
    result = model.step(features(**kwargs))
    if result["state"]:
        raise ValueError("Armstrong scalar projection must not own state")
    return result["outputs"]


def check():
    """Independent closed-form force and rectangular waveform witnesses."""
    if not __debug__:
        raise RuntimeError("Armstrong projection requires assertions enabled")
    model = load()
    args = dict(fc=3., fs=8., vs=.06, fv=2., period_s=PERIOD_S)
    error = 0.
    tests = 0
    splits = []
    for freq in (.1, 1., 5.):
        for lag in LAGS:
            for tick in range(0, round(1 / (freq * PERIOD_S)), 5):
                history = [
                    (k, .05 + .03 * math.sin(2 * math.pi * freq * k * PERIOD_S))
                    for k in range(tick - lag, tick + 1)
                ]
                out = project(model, history=history, tick=tick, delay_ticks=lag, **args)
                delayed = history[0][1]
                current = history[-1][1]
                # Independent rational form of source Eq7.
                f = 3. + 5. * .06**2 / (.06**2 + delayed**2) + 2. * delayed
                now = 3. + 5. * .06**2 / (.06**2 + current**2) + 2. * current
                error = max(
                    error, abs(f - out["delayed_force"]), abs(now - out["instant_force"]),
                    abs(f * current - out["friction_power"]),
                    abs(f - now - out["lag_difference"]),
                )
                assert out["friction_power"] > 0
                tests += 1
            # Equal current speed, opposite history orientation.
            half = round(.5 / (freq * PERIOD_S))
            def branch(tick, freq=freq, lag=lag):
                history = [
                    (k, .05 + .03 * math.sin(2 * math.pi * freq * k * PERIOD_S))
                    for k in range(tick - lag, tick + 1)
                ]
                history[-1] = tick, .05
                return project(model, history=history, tick=tick, delay_ticks=lag, **args)
            diff = branch(0)["delayed_force"] - branch(half)["delayed_force"]
            assert diff >= 0
            splits.append(dict(freq_hz=freq, delay_ticks=lag, force_split_n=diff))
    assert error < 1e-12
    return dict(
        source="Armstrong 1994 Eq5 and Eq7; derived transcription",
        samples=tests, max_numeric_difference=error, splits=splits,
        model_scope="source-bounded algebraic component; no continuous delay solver",
        scientific_acceptance="not_evaluated", hardware_experiment=False,
        author_reproduction=False,
    )


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
