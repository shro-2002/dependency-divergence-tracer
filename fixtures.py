"""Identical deterministic application workloads for both versions."""

import numpy as np

from consumer.calibration import calibrate
from consumer.ingestion import ingest
from consumer.solver import solve_signals


def solve_batch():
    matrices = np.array([[[2., 0.], [0., 4.]], [[4., 0.], [0., 8.]]])
    readings = np.array([[8., 16.], [16., 32.]])
    return solve_signals(matrices, readings)


CASES = {
    "promotion": lambda: calibrate(np.float32(16_777_216), 1.0),
    "promotion-control": lambda: calibrate(np.float64(16_777_216), np.float64(1.0)),
    "solve": solve_batch,
    "solve-control": lambda: solve_signals(np.diag([2., 4.]), np.array([8., 16.])),
    "copy": lambda: ingest([2, 4, 8], copy=False),
    "copy-control": lambda: ingest([2, 4, 8], copy=True),
}
