"""Run the upstream GeoPandas regression methods without the pytest runner."""

from geopandas.tests.test_geoseries import TestSeries


def wkb_with_missing():
    test = TestSeries()
    test.setup_method()
    return test.test_from_wkb_with_missing()


def wkb_without_missing():
    test = TestSeries()
    test.setup_method()
    return test.test_from_wkb()
