"""Materialize a batch and report whether conversion fell back."""

import numpy as np


def materialize(readings, copy):
    return np.array(readings, dtype=np.int64, copy=copy)


def ingest(readings, copy):
    try:
        return {"route": "requested", "readings": materialize(readings, copy)}
    except ValueError:
        return {"route": "fallback", "readings": np.asarray(readings, dtype=np.int64)}
