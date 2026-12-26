"""Planar P1 field gradients and Maxwell stress from nodal data, without xFEMM."""

import math

import numpy as np
from harmonics import LENGTH_M
from measure_masks import CODES, ELEMENTS, NODES, POINTS
from native import require

MODES = tuple(f"{name}_{kind}" for name in CODES for kind in ("continuous", "binary"))
MU0 = 4e-7 * math.pi


def field(raw):
    _, section = raw.split(b"[Solution]")
    data = section.splitlines()
    require(data[0] == b"" and int(data[1]) == NODES, "node count")
    require(int(data[NODES + 2]) == ELEMENTS, "element count")
    nodes = np.fromstring(b" ".join(data[2 : 2 + NODES]), dtype="<f8", sep=" ")
    start = NODES + 3
    cells = np.fromstring(b" ".join(data[start : start + ELEMENTS]), dtype="<i4", sep=" ")
    require(nodes.size == NODES * 4 and cells.size == ELEMENTS * 4, "record size")
    nodes = nodes.reshape(NODES, 4)
    require(np.all(np.isfinite(nodes)), "non-finite solution")
    return nodes[:, :2], cells.reshape(ELEMENTS, 4)[:, :3], nodes[:, 2]


def build_masks(weights):
    require(weights.shape == (4, NODES) and np.isfinite(weights).all(), "weights")
    native, continuous = weights[0], weights[1:]
    binary = continuous > 0.5
    require(np.array_equal(native, binary[0]), "regional threshold vs native")
    stats = {}
    for name, values, bits in zip(CODES, continuous, binary, strict=True):
        stats[name] = {
            "min": float(values.min()),
            "max": float(values.max()),
            "strictly_between_zero_and_one": int(((values > 0) & (values < 1)).sum()),
            "equal_to_threshold": int((values == 0.5).sum()),
            "ones_after_threshold": int(bits.sum()),
            "different_bits_from_native": int((bits != native).sum()),
        }
    modes = np.stack((continuous, binary), axis=1).reshape(len(MODES), NODES)
    return modes, stats


class Stress:
    """Keep exactly the triangles where any mask varies, in input order."""

    def __init__(self, xy, triangles, modes):
        require(xy.ndim == 2 and xy.shape[1] == 2 and np.isfinite(xy).all(), "vertices")
        require(
            triangles.ndim == 2
            and triangles.shape[1] == 3
            and 0 <= triangles.min() <= triangles.max() < len(xy),
            "triangle indices",
        )
        require(modes.shape[1] == len(xy) and np.isfinite(modes).all(), "mask shape")
        edges = xy[triangles[:, 1:]] - xy[triangles[:, :1]]
        edge_x, edge_y = edges[:, :, 0], edges[:, :, 1]
        det = edge_x[:, 0] * edge_y[:, 1] - edge_x[:, 1] * edge_y[:, 0]
        require(np.all(det > 0), "degenerate or reversed triangle")
        active = (np.ptp(modes[:, triangles], axis=2) != 0).any(axis=0)
        require(active.any(), "no support")
        subset = triangles[active]
        self.nodes, self.indices = np.unique(subset, return_inverse=True)
        self.indices = self.indices.reshape(subset.shape)
        self.x, self.y = xy[subset].mean(axis=1).T
        self.dx, self.dy, self.det = edge_x[active], edge_y[active], det[active]
        self.volume = self.det * (LENGTH_M / 2)
        self.nx, self.ny = self.gradient(-modes[:, self.nodes])

    def gradient(self, nodal):
        values = nodal[..., self.indices]
        du, dv = values[..., 1] - values[..., 0], values[..., 2] - values[..., 0]
        gx = (du * self.dy[:, 1] - dv * self.dy[:, 0]) / self.det
        gy = (dv * self.dx[:, 0] - du * self.dx[:, 1]) / self.det
        return gx, gy

    def torque(self, potential):
        require(
            potential.shape == self.nodes.shape and np.isfinite(potential).all(),
            "potential shape or value",
        )
        ax, ay = self.gradient(potential)
        bx, by = ay, -ax
        # r cross [(B dot n) B - (B dot B) n/2], with n = -grad(mask).
        cross_b = self.x * by - self.y * bx
        cross_n = self.x * self.ny - self.y * self.nx
        weighted = cross_b * (bx * self.nx + by * self.ny) - (bx**2 + by**2) * cross_n / 2
        return np.sum(self.volume * weighted / MU0, axis=1, dtype=np.float64)


def rms(values):
    return math.sqrt(math.fsum(float(x) ** 2 for x in values) / len(values))


def work(torque, step):
    intervals = ((float(a) + float(b)) / 2 for a, b in zip(torque[:-1], torque[1:], strict=True))
    return math.fsum(intervals) * math.radians(step)


def contrasts(trace):
    require(trace.shape == (POINTS, 7) and np.isfinite(trace).all(), "trace")
    result = {}
    for stride in (2, 1):
        data = trace[::stride]
        step = stride / 2
        baseline = data[:, 0]
        arms = {}
        for i, name in enumerate(CODES):
            a = data[:, 1 + 2 * i]
            b = data[:, 2 + 2 * i]
            arms[name] = {
                "continuous_work_J": work(a, step),
                "binary_work_J": work(b, step),
                "binary_minus_continuous_J": work(b - a, step),
                "continuous_vs_native_rms_Nm": rms(a - baseline),
                "binary_vs_native_rms_Nm": rms(b - baseline),
                "binary_vs_continuous_rms_Nm": rms(b - a),
            }
        result[str(step)] = {"native_work_J": work(baseline, step), "arms": arms}
    return result
