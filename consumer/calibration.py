"""Apply a one-count offset to a meter reading."""

import numpy as np


def calibrate(reading, offset):
    return reading + offset
