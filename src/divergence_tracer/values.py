"""Take bounded, detached snapshots without calling application value hooks."""

import json
import math
import sys

MAX_NODES = 256
MAX_DEPTH = 8
MAX_TEXT = 1024
MAX_PAYLOAD = 16_384
NUMPY_SCALARS = (
    "bool_", "int8", "int16", "int32", "int64", "uint8", "uint16", "uint32", "uint64",
    "longlong", "ulonglong", "float16", "float32", "float64",
)


class UnsupportedValue(ValueError):
    """The value cannot be captured completely within the supported format."""


_CANONICAL_ENCODER = json.JSONEncoder(sort_keys=True, allow_nan=False, separators=(",", ":"))


def canonical(value):
    return _CANONICAL_ENCODER.encode(value)


def snapshot(value):
    remaining = MAX_NODES
    remaining_text = MAX_TEXT
    numpy = sys.modules.get("numpy")
    numpy_types = () if numpy is None else tuple(vars(numpy).get(name) for name in NUMPY_SCALARS)

    def bounded_text(text):
        nonlocal remaining_text
        remaining_text -= len(text)
        if remaining_text < 0:
            raise UnsupportedValue("snapshot text limit exceeded")
        return text

    def visit(item, depth):
        nonlocal remaining
        remaining -= 1
        if remaining < 0 or depth > MAX_DEPTH:
            raise UnsupportedValue("snapshot node or depth limit exceeded (possibly cyclic)")
        kind = type(item)
        if item is None:
            return {"type": "none"}
        if kind is bool:
            return {"type": "bool", "value": item}
        if kind is int:
            if item.bit_length() > 256:
                raise UnsupportedValue("integer exceeds 256 bits")
            return {"type": "int", "value": item}
        if kind is float:
            if not math.isfinite(item):
                raise UnsupportedValue("non-finite float")
            return {"type": "float", "value": item}
        if kind is str:
            return {"type": "str", "value": bounded_text(item)}
        if kind is tuple or kind is list:
            if len(item) > remaining:
                raise UnsupportedValue("sequence exceeds snapshot node limit")
            return {"type": kind.__name__, "items": [visit(child, depth + 1) for child in item]}
        if kind is dict:
            if len(item) > remaining or any(type(key) is not str for key in item):
                raise UnsupportedValue("dictionary exceeds node limit or has a non-string key")
            values = {bounded_text(key): visit(item[key], depth + 1) for key in sorted(item)}
            return {"type": "dict", "items": values}
        if numpy is not None:
            is_array = kind is vars(numpy).get("ndarray")
            if is_array or any(kind is scalar for scalar in numpy_types):
                dtype = item.dtype
                if dtype.kind not in "biuf" or dtype.itemsize > 8:
                    raise UnsupportedValue("unsupported NumPy dtype")
                if item.size > remaining or item.ndim > MAX_DEPTH:
                    raise UnsupportedValue("NumPy value exceeds snapshot size or rank limit")
                data = item.ravel().tolist() if is_array else [item.item()]
                if dtype.kind == "f" and not all(math.isfinite(element) for element in data):
                    raise UnsupportedValue("non-finite NumPy float")
                remaining -= len(data)
                return {
                    "type": "ndarray" if is_array else "numpy_scalar",
                    "dtype": dtype.str,
                    "shape": list(item.shape),
                    "data": data,
                }
        name = type.__getattribute__(kind, "__name__")
        raise UnsupportedValue(f"unsupported value type {name[:120]}")

    result = visit(value, 0)
    # These exact primitive types have fixed-size metadata and already passed
    # the 256-bit integer and finite float checks. Their JSON is under 128 bytes.
    if (result["type"] not in ("none", "bool", "int", "float") or MAX_PAYLOAD < 128) and len(
        canonical(result)
    ) > MAX_PAYLOAD:
        raise UnsupportedValue("snapshot JSON byte limit exceeded")
    return result


def observed(value):
    try:
        return {"snapshot": snapshot(value)}
    except UnsupportedValue as error:
        return {"unsupported": str(error)}


def exception_type(exception):
    cls = type(exception)
    module = type.__dict__["__module__"].__get__(cls)
    name = type.__dict__["__qualname__"].__get__(cls)
    if type(module) is not str or len(module) + len(name) > 240:
        return {"unsupported": "exception type has invalid or oversized metadata"}
    return {"exception": f"{module}.{name}"}
