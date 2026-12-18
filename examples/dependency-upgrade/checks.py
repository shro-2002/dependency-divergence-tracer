"""Select the existing deterministic promotion workload for the CI example."""

from fixtures import CASES


def meter_reading():
    return CASES["promotion"]()
