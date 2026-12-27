"""Environment-variable configuration."""
import os
from dataclasses import dataclass

# Device type -> how it is read.
DRIVERS = {"refrigerator": "ocf", "soundbar": "power", "tv": "power"}
INFLUX_VARS = ("INFLUX_URL", "INFLUX_TOKEN", "INFLUX_ORG", "INFLUX_BUCKET")


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class Device:
    name: str
    type: str
    host: str

    @property
    def driver(self) -> str:
        return DRIVERS[self.type]


@dataclass(frozen=True)
class Config:
    devices: tuple
    poll_interval_s: float
    dry_run: bool
    influx_url: str = ""
    influx_token: str = ""
    influx_org: str = ""
    influx_bucket: str = ""


def parse_devices(spec: str) -> tuple:
    """Parse "name=type@host,name=type@host"."""
    devices = []
    for entry in filter(None, (e.strip() for e in spec.split(","))):
        name, eq, rest = entry.partition("=")
        kind, at, host = rest.partition("@")
        name, kind, host = name.strip(), kind.strip().lower(), host.strip()
        if not (eq and at and name and host):
            raise ConfigError(f"SAMSUNG_DEVICES entry {entry!r} is not name=type@host")
        if kind not in DRIVERS:
            raise ConfigError(f"unknown device type {kind!r}; use one of {', '.join(DRIVERS)}")
        devices.append(Device(name, kind, host))
    if not devices:
        raise ConfigError("SAMSUNG_DEVICES is empty")
    if len({d.name for d in devices}) != len(devices):
        raise ConfigError("device names must be unique")
    return tuple(devices)


def load(env=None) -> Config:
    env = os.environ if env is None else env
    dry_run = env.get("SAMSUNG_DRY_RUN", "").lower() == "true"
    missing = [v for v in INFLUX_VARS if not env.get(v)]
    if missing and not dry_run:
        raise ConfigError(f"missing environment variables: {', '.join(missing)}")
    try:
        interval_ms = int(env.get("SAMSUNG_POLL_INTERVAL") or 60000)
    except ValueError:
        raise ConfigError("SAMSUNG_POLL_INTERVAL must be a number of milliseconds") from None
    if interval_ms < 5000:
        raise ConfigError("SAMSUNG_POLL_INTERVAL must be at least 5000 ms")
    return Config(
        devices=parse_devices(env.get("SAMSUNG_DEVICES", "")),
        poll_interval_s=interval_ms / 1000,
        dry_run=dry_run,
        **{v.lower(): env.get(v, "") for v in INFLUX_VARS},
    )
