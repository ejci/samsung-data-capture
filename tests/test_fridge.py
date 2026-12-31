from samsung_capture.config import Device
from samsung_capture.fridge import rows
from samsung_capture.influx import build_points

P = "x.com.samsung.da."


def test_layout():
    out = rows({
        "/temperatures/vs/0": {P + "items": [
            {P + "id": "0", P + "description": "Freezer", P + "current": "-17", P + "desired": "-18"}]},
        "/door/cooler/0": {"openState": "Open"},
        "/doors/vs/0": {P + "items": [{P + "id": "0", P + "openState": "Close"}]},
        "/energy/consumption/vs/0": {P + "instantaneousPower": "48", P + "cumulativePower": "216620",
                                     P + "cumulativeUnit": "Wh"},
        "/refrigeration/vs/0": {P + "rapidFridge": "Off"},
        "/information/vs/0": {P + "serialNum": "secret"},
    })
    assert out == [({"compartment": "freezer"}, {"current": -17.0, "desired": -18.0})]
    line = build_points(Device("f", "refrigerator", "10.0.0.2"), out)[0].to_line_protocol()
    assert line == "samsung_refrigerator,compartment=freezer,device=f current=-17,desired=-18"


def test_doors_and_energy_are_not_stored():
    assert rows({
        "/temperatures/vs/0": {P + "items": [{P + "description": "Cooler", P + "current": "6"}]},
        "/door/cooler/0": {"openState": "Open"},
        "/doors/vs/0": {P + "items": [{P + "id": "1", P + "openState": "Close"}]},
        "/energy/consumption/vs/0": {P + "cumulativePower": "216620"},
    }) == [({"compartment": "fridge"}, {"current": 6.0})]


def test_nothing_reported():
    assert rows({}) == []
