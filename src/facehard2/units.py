"""Explicit unit conversions.

Convention for the calculation core: English units (inches, pounds, feet/sec, degrees)
to match Okun's FACEHARD/M79APCLC and the Hstfrmla.php formulae. The GUI may accept
SI input but converts at the boundary; the calc layer never sees mixed units.
"""

from __future__ import annotations

import math

# Length
INCHES_PER_MM = 1.0 / 25.4
MM_PER_INCH = 25.4
INCHES_PER_CM = 1.0 / 2.54
INCHES_PER_M = 1.0 / 0.0254

# Weight / mass
LB_PER_KG = 2.2046226218
KG_PER_LB = 0.45359237

# Velocity
FPS_PER_MPS = 3.280839895
MPS_PER_FPS = 0.3048

# Distance (range)
YARDS_PER_M = 1.0 / 0.9144
M_PER_YARD = 0.9144


def in_from_mm(x_mm: float) -> float:
    return x_mm * INCHES_PER_MM


def mm_from_in(x_in: float) -> float:
    return x_in * MM_PER_INCH


def in_from_cm(x_cm: float) -> float:
    return x_cm * INCHES_PER_CM


def lb_from_kg(x_kg: float) -> float:
    return x_kg * LB_PER_KG


def kg_from_lb(x_lb: float) -> float:
    return x_lb * KG_PER_LB


def fps_from_mps(v_mps: float) -> float:
    return v_mps * FPS_PER_MPS


def mps_from_fps(v_fps: float) -> float:
    return v_fps * MPS_PER_FPS


def yd_from_m(d_m: float) -> float:
    return d_m * YARDS_PER_M


def m_from_yd(d_yd: float) -> float:
    return d_yd * M_PER_YARD


def deg_from_rad(rad: float) -> float:
    return math.degrees(rad)


def rad_from_deg(deg: float) -> float:
    return math.radians(deg)
