from code2board.verify.net_from_geometry import (
    PinGeom,
    WireGeom,
    conflicts,
    nets_from_geometry,
    pins_from_raw,
    wires_from_raw,
)


def test_pin_endpoint_for_rotation():
    assert PinGeom("1", 100, 100, 0, 10).endpoint == (90, 100)
    assert PinGeom("1", 100, 100, 90, 10).endpoint == (100, 90)
    assert PinGeom("1", 100, 100, 180, 10).endpoint == (110, 100)
    assert PinGeom("1", 100, 100, 270, 10).endpoint == (100, 110)


def test_nets_from_geometry_matches_wire_at_pin_endpoint():
    pins = [PinGeom("9", 325, 270, 0, 10)]          # endpoint (315, 270)
    wires = [WireGeom("SDA_TEST", ((315, 270), (345, 270)))]
    assert nets_from_geometry(pins, wires) == {"9": "SDA_TEST"}


def test_wire_not_touching_pin_is_ignored():
    pins = [PinGeom("9", 325, 270, 0, 10)]
    wires = [WireGeom("X", ((500, 500), (530, 500)))]
    assert nets_from_geometry(pins, wires) == {}


def test_empty_net_wire_ignored():
    pins = [PinGeom("9", 325, 270, 0, 10)]
    wires = [WireGeom("   ", ((315, 270), (345, 270)))]
    assert nets_from_geometry(pins, wires) == {}


def test_polyline_endpoints_used_not_midpoints():
    pins = [PinGeom("1", 100, 100, 0, 10)]           # endpoint (90, 100)
    wires = [WireGeom("N", ((90, 100), (80, 100), (80, 120), (200, 200)))]
    assert nets_from_geometry(pins, wires) == {"1": "N"}


def test_conflicting_nets_detected():
    pins = [PinGeom("9", 325, 270, 0, 10)]
    wires = [
        WireGeom("A", ((315, 270), (345, 270))),
        WireGeom("B", ((315, 270), (315, 240))),
    ]
    assert nets_from_geometry(pins, wires) == {"9": "A"}
    assert conflicts(pins, wires) == {"9": ["A", "B"]}


def test_raw_parsing():
    pins = pins_from_raw([{"pinNumber": 7, "x": 1, "y": 2, "rotation": 180, "pinLength": 5}])
    wires = wires_from_raw([{"net": "GND", "line": [1, 2, 3, 4]}])
    assert pins[0].key == "7" and pins[0].endpoint == (6, 2)
    assert wires[0].endpoints == ((1, 2), (3, 4))
