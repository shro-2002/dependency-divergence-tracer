"""Preserve exact integer snapshot semantics on the scalar fast path."""

import unittest
from unittest.mock import patch

from divergence_tracer import values


class IntegerSnapshotTests(unittest.TestCase):
    def test_exact_integer_width_preserves_sign_and_nested_shape(self):
        for value in (0, 1, -1, 1 << 255, (1 << 256) - 1, -((1 << 256) - 1)):
            with self.subTest(value=value):
                expected = {"type": "int", "value": value}
                self.assertEqual(values.snapshot(value), expected)
                self.assertEqual(values.snapshot([value]), {"type": "list", "items": [expected]})

    def test_larger_integers_are_incomplete(self):
        for value in (1 << 256, -(1 << 256)):
            with self.subTest(value=value):
                for item in (value, [value]):
                    self.assertEqual(values.observed(item), {"unsupported": "integer exceeds 256 bits"})

    def test_boolean_keeps_its_own_snapshot_type(self):
        for value in (False, True):
            self.assertEqual(values.snapshot(value), {"type": "bool", "value": value})
            self.assertNotEqual(values.snapshot(value), values.snapshot(int(value)))

    def test_integer_subclasses_remain_unsupported_without_hooks(self):
        class ApplicationInteger(int):
            def __getattribute__(self, name):
                raise AssertionError(f"application attribute hook: {name}")

            def __int__(self):
                raise AssertionError("application conversion hook")

            def bit_length(self):
                raise AssertionError("application size hook")

        for value in (ApplicationInteger(42), [ApplicationInteger(42)]):
            self.assertEqual(values.observed(value), {"unsupported": "unsupported value type ApplicationInteger"})

    def test_scalar_respects_tightened_node_depth_and_payload_limits(self):
        for bound, limit in (("MAX_NODES", 0), ("MAX_DEPTH", -1)):
            with self.subTest(bound=bound), patch.object(values, bound, limit):
                self.assertIn("node or depth limit", values.observed(42)["unsupported"])
        record = {"type": "int", "value": -((1 << 256) - 1)}
        size = len(values.canonical(record))
        with patch.object(values, "MAX_PAYLOAD", size):
            self.assertEqual(values.snapshot(record["value"]), record)
        with patch.object(values, "MAX_PAYLOAD", size - 1):
            self.assertEqual(values.observed(record["value"]),
                             {"unsupported": "snapshot JSON byte limit exceeded"})
