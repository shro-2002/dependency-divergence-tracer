"""Run upstream GeoPandas tests and issue 3713 against the pinned consumer."""

import pandas as pd

from geopandas import GeoSeries
from geopandas.tests.test_geoseries import TestSeries

# Published hex WKB input from https://github.com/geopandas/geopandas/issues/3713.
ISSUE_WKB = (
    "01020000A06A080000040000009A999999E9CE2B41333333F3C84A5A410000000000408FC0"
    "3333333332CF2B41333333F3B84A5A410000000000408FC00000000034CF2B41CDCCCC6CB84A5A"
    "410000000000408FC0BDEE248434CF2B413B6817FAB74A5A410000000000408FC0"
)


def wkb_with_missing():
    test = TestSeries()
    test.setup_method()
    return test.test_from_wkb_with_missing()


def wkb_without_missing():
    test = TestSeries()
    test.setup_method()
    return test.test_from_wkb()


def reported_hex_with_missing():
    return GeoSeries.from_wkb(pd.Series([ISSUE_WKB, None]))


def reported_hex_control():
    result = GeoSeries.from_wkb(pd.Series([ISSUE_WKB]))
    return tuple(result.isna().tolist())
