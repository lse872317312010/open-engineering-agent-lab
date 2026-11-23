"""Thermal FE on the winding and iron elements of the live XFEMM mesh."""

from dataclasses import dataclass

import numpy as np
from p7_slotless_model import DEPTH_M, PHASES, WINDING_SECTORS
from scipy.sparse import diags
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import factorized
from skfem import Basis, BilinearForm, ElementTriP1, FacetBasis, MeshTri
from skfem.helpers import dot, grad


@dataclass(frozen=True)
class StatorMesh:
    xy_m: np.ndarray
    triangles: np.ndarray
    phases: np.ndarray
    depth_m: float
    inner_radius_m: float
    outer_radius_m: float
    inner_tolerance_m: float = 1e-5


def slotless_mesh(folder):
    nodes = np.loadtxt(folder / "nodes.csv", delimiter=",") * 1e-3
    elements = np.loadtxt(folder / "triangles.csv", delimiter=",", dtype=int)
    stator = elements[np.isin(elements[:, 3], [2, 3])]
    triangles = stator[:, :3] - 1
    xy = nodes[triangles].mean(axis=1)
    angle = np.mod(np.arctan2(xy[:, 1], xy[:, 0]), 2 * np.pi)
    sector = np.floor(angle / (np.pi / 3)).astype(int) % 6
    phases = np.array([PHASES.index(name) for name, _ in WINDING_SECTORS])[sector]
    return StatorMesh(nodes, triangles, np.where(stator[:, 3] == 3, phases, -1),
                      DEPTH_M, .022, .04)


class StatorThermalFE:
    """Backward-Euler conduction and convection with conservative phase heat loads."""

    def __init__(self, field_folder, interval_s, initial_c, ambient_c, *, layout=None):
        layout = slotless_mesh(field_folder) if layout is None else layout
        present, dense = np.unique(layout.triangles, return_inverse=True)
        mesh = MeshTri(layout.xy_m[present].T, dense.reshape(-1, 3).T)
        phases = layout.phases
        copper = phases >= 0
        boundary = mesh.boundary_facets()
        radii = np.linalg.norm(mesh.p[:, mesh.facets[:, boundary]], axis=0)
        # Mesh vertices on subdivided circle chords can lie inside the design radius.
        outer = np.all(np.isclose(radii, layout.outer_radius_m, atol=1e-5, rtol=0), axis=0)
        inner = np.all(np.isclose(radii, layout.inner_radius_m, atol=layout.inner_tolerance_m,
                                  rtol=0), axis=0)
        if not outer.any() or not inner.any() or not np.all(inner | outer):
            raise ValueError("winding/stator mesh must have a conforming annular boundary")

        basis = Basis(mesh, ElementTriP1())
        surface = FacetBasis(mesh, ElementTriP1(), facets=boundary[outer])
        conductivity = np.where(copper, 1.5, 25.)
        heat_capacity = np.where(copper, 2.5e6, 3.5e6)

        @BilinearForm
        def conduction(u, v, w):
            return layout.depth_m * conductivity[:, None] * dot(grad(u), grad(v))

        @BilinearForm
        def storage(u, v, w):
            return layout.depth_m * heat_capacity[:, None] * u * v

        @BilinearForm
        def convection(u, v, w):
            return layout.depth_m * 20 * u * v

        robin = convection.assemble(surface)
        stiffness = conduction.assemble(basis) + robin
        if connected_components(stiffness, directed=False)[0] != 1:
            raise ValueError("winding and back iron must be thermally connected")
        mass = np.asarray(storage.assemble(basis).sum(axis=1)).ravel()
        heat_shape = np.zeros((mesh.nvertices, 3))
        element_volume = basis.dx.sum(axis=1) * DEPTH_M
        for phase in range(3):
            region = copper & (phases == phase)
            np.add.at(heat_shape[:, phase], mesh.t[:, region].ravel(),
                      np.tile(element_volume[region] / 3, 3))
        totals = heat_shape.sum(axis=0)
        if np.any(totals <= 0) or np.any(mass <= 0):
            raise ValueError("all three winding volumes and nodal masses must be positive")

        self.mesh = mesh
        self.copper_elements = copper
        self.heat_shape = heat_shape / totals
        self.mass = mass
        self.robin = np.asarray(robin.sum(axis=0)).ravel()
        self.solve = factorized((diags(mass) + interval_s * stiffness).tocsc())
        self.relative_temp_k = np.full(mesh.nvertices, initial_c - ambient_c)
        self.ambient_c = ambient_c
        self.interval_s = interval_s

    def winding_temperatures(self):
        return self.ambient_c + self.heat_shape.T @ self.relative_temp_k

    def resistance_ohm(self):
        return float(.3 * (1 + .00393 * (self.winding_temperatures().mean() - 25)))

    def step(self, copper_energy_j):
        energy = np.asarray(copper_energy_j, dtype=float)
        if energy.shape != (3,) or not np.isfinite(energy).all() or np.any(energy < 0):
            raise ValueError("thermal input must give three finite nonnegative phase energies")
        previous = self.relative_temp_k
        applied = self.heat_shape @ energy
        updated = self.solve(self.mass * previous + applied)
        if not np.all(np.isfinite(updated)):
            raise RuntimeError("thermal FE solution is nonfinite")
        stored = float(self.mass @ (updated - previous))
        cooling = float(self.interval_s * (self.robin @ updated))
        residual = float(energy.sum() - stored - cooling)
        if abs(residual) > 1e-8:
            raise RuntimeError("thermal FE energy balance failed")
        self.relative_temp_k = updated
        return {"copper_j": float(energy.sum()), "storage_increment_j": stored,
                "convection_j": cooling, "balance_j": residual,
                "winding_temp_c": self.winding_temperatures().tolist(),
                "resistance_ohm_next": self.resistance_ohm()}
