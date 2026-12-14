"""Expose the original deterministic cases as individually callable entry points."""

from fixtures import CASES

promotion = CASES["promotion"]
promotion_control = CASES["promotion-control"]
solve = CASES["solve"]
solve_control = CASES["solve-control"]
copy = CASES["copy"]
copy_control = CASES["copy-control"]
