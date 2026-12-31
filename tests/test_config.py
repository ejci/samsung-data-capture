import pytest

from samsung_capture import config

ENV = {
    "SAMSUNG_DEVICES": "fridge=refrigerator@10.0.0.2, tv1=TV@10.0.0.3",
    "INFLUX_URL": "u", "INFLUX_TOKEN": "t", "INFLUX_ORG": "o", "INFLUX_BUCKET": "b",
}


def test_load():
    cfg = config.load(ENV)
    assert [(d.name, d.type, d.driver) for d in cfg.devices] == [
        ("fridge", "refrigerator", "ocf"), ("tv1", "tv", "power")]
    assert [cfg.interval_s(d) for d in cfg.devices] == [900, 60]


def test_fridge_interval_can_be_set():
    assert config.load({**ENV, "SAMSUNG_FRIDGE_POLL_INTERVAL": "300000"}).fridge_poll_interval_s == 300


def test_dry_run_needs_no_influx():
    assert config.load({"SAMSUNG_DEVICES": "a=tv@h", "SAMSUNG_DRY_RUN": "true"}).dry_run


@pytest.mark.parametrize("change", [
    {"SAMSUNG_DEVICES": ""},
    {"SAMSUNG_DEVICES": "nohost=tv"},
    {"SAMSUNG_DEVICES": "a=toaster@h"},
    {"SAMSUNG_DEVICES": "a=tv@h,a=tv@i"},
    {"SAMSUNG_POLL_INTERVAL": "10"},
    {"SAMSUNG_FRIDGE_POLL_INTERVAL": "soon"},
    {"INFLUX_TOKEN": ""},
])
def test_rejects(change):
    with pytest.raises(config.ConfigError):
        config.load({**ENV, **change})
