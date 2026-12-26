#!/usr/bin/env python3
"""The matching model embedded in MobileLocalizer.java: the eight nearest map points of each query descriptor, by dot product.

Query [q, 64] times the transposed map [64, t] gives every similarity; TopK keeps the best eight, so that the app's
ratio test can skip neighbours that are the same physical spot. Descriptors have unit
length, so sqrt(2 - 2·similarity) is the L2 distance the previous OpenCV matcher returned. The file is written by hand
so that generating it needs no packages.
"""
import argparse
import base64
from pathlib import Path


def varint(n):
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        out.append(b | (0x80 if n else 0))
        if not n:
            return bytes(out)


def field(number, value):
    """One protobuf field: an integer, or a length-delimited string or message."""
    if isinstance(value, int):
        return varint(number << 3) + varint(value)
    if isinstance(value, str):
        value = value.encode()
    return varint(number << 3 | 2) + varint(len(value)) + value


FLOAT, INT64 = 1, 7
NEIGHBOURS = 8  # MobileLocalizer.NEIGHBOURS


def value_info(name, elem, shape):
    dims = b"".join(field(1, field(2, d) if isinstance(d, str) else field(1, d)) for d in shape)
    return field(1, name) + field(2, field(1, field(1, elem) + field(2, dims)))


def node(op, inputs, outputs, attributes=()):
    body = b"".join(field(1, i) for i in inputs) + b"".join(field(2, o) for o in outputs) + field(4, op)
    for key, value in attributes:
        body += field(5, field(1, key) + field(3, value) + field(20, 2))  # an INT attribute
    return field(1, body)


def model():
    kept = NEIGHBOURS.to_bytes(8, "little")
    k = field(1, 1) + field(2, INT64) + field(8, "k") + field(9, kept)
    graph = (node("MatMul", ["consulta", "mapa"], ["parecido"])
             + node("TopK", ["parecido", "k"], ["mejores", "indices"], [("axis", 1), ("largest", 1), ("sorted", 1)])
             + field(2, "emparejar") + field(5, k)
             + field(11, value_info("consulta", FLOAT, ["q", 64])) + field(11, value_info("mapa", FLOAT, [64, "t"]))
             + field(12, value_info("mejores", FLOAT, ["q", NEIGHBOURS]))
             + field(12, value_info("indices", INT64, ["q", NEIGHBOURS])))
    # IR 8, opset 13.
    return field(1, 8) + field(7, graph) + field(8, field(1, "") + field(2, 13))


def main():
    """Prints the base64 text for PAIRING_MODEL; with a path, also writes the .onnx there for testing."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("salida", nargs="?", type=Path)
    args = parser.parse_args()
    if args.salida:
        args.salida.write_bytes(model())
    print(base64.b64encode(model()).decode())


if __name__ == "__main__":
    main()
