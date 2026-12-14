"""Pandas migration cases with explicit consumer observations."""

import pandas as pd


def inferred_dtype():
    return str(pd.Series(["north", "south"]).dtype)


def explicit_dtype():
    return str(pd.Series(["north", "south"], dtype="object").dtype)


def missing_after_cast():
    labels = pd.Series(["north", None], dtype="object")
    return bool(labels.astype(str).isna().iat[1])


def missing_without_cast():
    labels = pd.Series(["north", None], dtype="object")
    return bool(labels.isna().iat[1])


def shallow_copy_mutation():
    original = pd.Series([10, 20], dtype="int64")
    copy = original.copy(deep=False)
    copy.iat[0] = 99
    return int(original.iat[0])


def deep_copy_mutation():
    original = pd.Series([10, 20], dtype="int64")
    copy = original.copy(deep=True)
    copy.iat[0] = 99
    return int(original.iat[0])


def raw_nullable_series():
    return pd.Series(["north", None], dtype="string")
