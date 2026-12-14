import json


def calibrate(value):
    return (value * 19 + 11) % 997


def scalar_batch():
    total = 0
    for i in range(1500):
        total += calibrate(i)
    return total


def read_record(record):
    row = json.loads(record)
    return {"score": row["score"] * 2, "label": row["label"], "valid": row["valid"]}


def json_ingestion():
    record = '{"score":37,"label":"synthetic-input","valid":true}'
    total = 0
    for _ in range(512):
        total += read_record(record)["score"]
    return total


def solve(matrix, target):
    import numpy as np

    result = np.linalg.solve(matrix, target)
    return float(result[0])


def numpy_solver():
    import numpy as np

    size = 192
    matrix = np.eye(size) * 3.0
    matrix += 1.0 / size
    target = np.arange(size, dtype=np.float64)
    total = 0
    for _ in range(48):
        total += solve(matrix, target)
    return total
