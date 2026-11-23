"""Shared open two-pole slotless PMSM geometry for FEMM and XFEMM."""

import numpy as np
from p7_femm_reference import MU0

DEPTH_M = .04
PHASES = ("A", "B", "C")
WINDING_SECTORS = (("B", -20), ("A", 20), ("C", -20),
                   ("B", 20), ("A", -20), ("C", 20))


def xy(radius, angle):
    return radius*np.cos(angle), radius*np.sin(angle)


def build_motor(api, h, gap_h, arc):
    api.newdocument(0)
    api.mi_probdef(0, "millimeters", "planar", 1e-10, 40, 30)
    api.mi_smartmesh(0)
    api.mi_addmaterial("air", 1, 1, 0, 0, 0)
    api.mi_addmaterial("pm", 1.05, 1.05, 1.2/(MU0*1.05), 0, 0)
    api.mi_addmaterial("copper", 1, 1, 0, 0, 58)
    api.mi_addmaterial("stator", 1000, 1000, 0, 0, 0)
    api.mi_addboundprop("A0", 0, 0, 0, 0, 0, 0, 0, 0, 0)
    for phase in PHASES:
        api.mi_addcircprop(phase, 0, 1)
    for radius in (20., 22., 28., 40.):
        for k in range(6):
            api.mi_addnode(*xy(radius, k*np.pi/3))
        for k in range(6):
            api.mi_addarc(*xy(radius, k*np.pi/3),
                           *xy(radius, ((k+1) % 6)*np.pi/3), 60, arc)
        if radius == 40:
            for k in range(6):
                api.mi_selectarcsegment(*xy(radius, (k+.5)*np.pi/3))
            api.mi_setarcsegmentprop(arc, "A0", 0, 0)
            api.mi_clearselected()
    for k in range(6):
        api.mi_addsegment(*xy(22, k*np.pi/3), *xy(28, k*np.pi/3))
    for x, material, mesh_size, group in (
        (0., "pm", h, 1), (21., "air", gap_h, 4), (34., "stator", h, 2)):
        api.mi_addblocklabel(x, 0)
        api.mi_selectlabel(x, 0)
        api.mi_setblockprop(material, 0, mesh_size, "", 0, group, 0)
        api.mi_clearselected()
    for k, (phase, turns) in enumerate(WINDING_SECTORS):
        location = xy(25, (k+.5)*np.pi/3)
        api.mi_addblocklabel(*location)
        api.mi_selectlabel(*location)
        api.mi_setblockprop("copper", 0, h, phase, 0, 3, turns)
        api.mi_clearselected()
