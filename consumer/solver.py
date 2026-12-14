"""Recover signal values from calibration matrices."""

import numpy as np


def solve_signals(matrix, readings):
    return np.linalg.solve(matrix, readings)
