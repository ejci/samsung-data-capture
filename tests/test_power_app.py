import pytest
import requests

from samsung_capture import app, power
from samsung_capture.config import Device


class Response:
    def __init__(self, state):
        self.state = state

    def raise_for_status(self):
        pass

    def json(self):
        return {"device": {"PowerState": self.state} if self.state else {}}


@pytest.mark.parametrize("state, expected", [
    ("on", {"powered_on": True, "power_state_str": "on"}),
    ("standby", {"powered_on": False, "power_state_str": "standby"}),
    (None, {"powered_on": True}),
])
def test_power_state(monkeypatch, state, expected):
    monkeypatch.setattr(power.requests, "get", lambda url, timeout: Response(state))
    assert power.PowerDevice("h").read() == [({}, expected)]


class Writer:
    def __init__(self):
        self.points, self.errors = [], []

    def write(self, points):
        self.points += [p.to_line_protocol() for p in points]

    def error(self, context, message):
        self.errors.append(message)


def run(device, error):
    def read():
        raise error

    writer, state = Writer(), {}
    for _ in range(3):
        app.poll(device, read, writer, state)
    return writer


def test_silent_tv_is_off():
    writer = run(Device("tv1", "tv", "h"), requests.ConnectTimeout("off"))
    assert writer.errors == []
    assert writer.points[0].startswith("samsung_tv,")
    assert "powered_on=false" in writer.points[0] and "reachable=false" in writer.points[1]


def test_fridge_outage_is_recorded_once():
    writer = run(Device("f", "refrigerator", "h"), ConnectionError("gone"))
    assert len(writer.errors) == 1
    assert len(writer.points) == 3 and "reachable=false" in writer.points[0]
