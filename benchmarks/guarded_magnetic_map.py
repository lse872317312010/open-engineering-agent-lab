"""Reject out-of-domain evaluations of an upstream dq magnetic map."""
from math import isfinite

import numpy as np

DQ_SCALAR_TYPES = (complex, float, np.complex128, np.float64)


class MagneticDomainError(ValueError):
    """A requested map evaluation is outside its explicitly supplied domain."""


class TrainingHull:
    """Convex geometric support from two-dimensional training points."""

    def __init__(self, points):
        from scipy.spatial import ConvexHull, QhullError

        points = np.asarray(points)
        if points.ndim != 1 or len(points) < 3 or not np.isfinite(points).all():
            raise ValueError("training support needs at least three finite dq points")
        xy = np.column_stack((points.real, points.imag))
        try:
            self.equations = ConvexHull(xy).equations
        except QhullError as exc:
            raise ValueError("training support must span a two-dimensional dq region") from exc
        # The facet normals have unit length. This tolerance is in the input's SI unit.
        self.tolerance = 64 * np.finfo(float).eps * float(max(1.0, np.max(np.abs(xy))))

    def contains(self, dq):
        if type(dq) in DQ_SCALAR_TYPES:
            xy = np.array((dq.real, dq.imag))
        else:
            values = np.asarray(dq)
            xy = np.stack((values.real, values.imag), axis=-1)
        normals, offsets = self.equations[:, :2], self.equations[:, 2]
        projections = xy @ normals.T
        projections += offsets
        return np.all(projections <= self.tolerance, axis=-1)


class GuardedMagneticMap:
    """Wrap a callable map and a domain predicate without changing their algorithms.

    The predicate accepts a complex scalar or array and must return a boolean scalar
    or an identically shaped boolean array. It must represent the source model's
    declared valid domain; a convex hull alone does not certify physical validity.
    A guard only covers calls routed through this wrapper.
    """

    def __init__(self, magnetic_map, domain):
        if not callable(magnetic_map) or not callable(domain):
            raise TypeError("magnetic_map and domain must be callable")
        self.magnetic_map = magnetic_map
        self.domain = domain
        self.evaluations = 0
        self.rejected = 0
        self.jacobian_evaluations = 0
        self.first_rejection = None

    def _reject(self, reason, operation, point=None):
        self.rejected += 1
        if self.first_rejection is None:
            self.first_rejection = {"operation": operation, "reason": reason}
            if point is not None:
                self.first_rejection["dq"] = [float(point.real), float(point.imag)]
        raise MagneticDomainError(reason)

    def _check_input(self, dq, operation):
        scalar = type(dq) in DQ_SCALAR_TYPES
        values = None if scalar else np.asarray(dq)
        if scalar:
            finite = isfinite(dq.real) and isfinite(dq.imag)
        else:
            finite = np.issubdtype(values.dtype, np.number) and np.isfinite(values).all()
        if not finite:
            self._reject("map input must be finite numeric dq", operation)
        decision = self.domain(dq)
        outside = "map input is outside the declared domain"
        if scalar and type(decision) in (bool, np.bool_):
            if not decision:
                self._reject(outside, operation, dq)
            return ()
        if scalar:
            values = np.asarray(dq)
        allowed = np.asarray(decision)
        if allowed.dtype != np.bool_ or allowed.shape != values.shape:
            raise ValueError("domain predicate must return matching boolean shape")
        if not allowed.all():
            self._reject(outside, operation, values[~allowed][0])
        return values.shape

    def __call__(self, dq):
        shape = self._check_input(dq, "value")
        self.evaluations += 1
        output = self.magnetic_map(dq)
        if shape == () and type(output) in DQ_SCALAR_TYPES:
            finite = isfinite(output.real) and isfinite(output.imag)
        else:
            result = np.asarray(output)
            if result.shape != shape or not np.issubdtype(result.dtype, np.number):
                raise ValueError("magnetic map output must be numeric and match input shape")
            finite = np.isfinite(result).all()
        if not finite:
            raise ValueError("magnetic map returned nonfinite values")
        return output

    def __getattr__(self, name):
        # Only expose a Jacobian when the wrapped upstream map actually supplies one.
        if name != "jacobian":
            raise AttributeError(name)
        upstream = self.magnetic_map.jacobian
        if not callable(upstream):
            raise AttributeError(name)

        def checked_jacobian(dq):
            shape = self._check_input(dq, "jacobian")
            self.jacobian_evaluations += 1
            result = np.asarray(upstream(dq))
            if result.shape != shape + (2, 2) or not np.isfinite(result).all():
                raise ValueError("magnetic map Jacobian must be finite and have shape (..., 2, 2)")
            return result

        return checked_jacobian
