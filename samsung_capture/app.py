"""One polling thread per appliance."""
import logging
import signal
import threading

import requests
from influxdb_client import Point

from .fridge import rows
from .influx import DryRunWriter, InfluxWriter, build_points
from .ocf import OcfDevice, mint_certificate
from .power import PowerDevice

log = logging.getLogger("samsung_capture")


def make_reader(device, certificate):
    """(read() -> rows, close())."""
    if device.driver == "power":
        power = PowerDevice(device.host)
        return power.read, power.close
    appliance = OcfDevice(device.host, certificate)
    return lambda: rows(appliance.read()), appliance.close


def status_point(device, reachable: bool):
    return (
        Point("samsung_status")
        .tag("device", device.name)
        .tag("type", device.type)
        .field("reachable", reachable)
    )


def poll(device, read, writer, state: dict) -> None:
    """One poll. TVs and soundbars stop answering when switched off, so silence
    from them is stored as "off", not as an error. Other failures are recorded
    once, not on every poll while they last."""
    ctx = {"device": device.name}
    reachable, error = True, None
    try:
        points = build_points(device, read())
    except (requests.ConnectionError, requests.Timeout):
        # Only the power reader uses requests.
        reachable = False
        points = build_points(device, [({}, {"powered_on": False})])
    except Exception as err:
        reachable, error, points = False, f"{type(err).__name__}: {err}", []
    points.append(status_point(device, reachable))
    try:
        writer.write(points)
    except Exception as err:
        log.error("InfluxDB write failed", extra={"ctx": {**ctx, "err": str(err)}})
        return
    if error and error != state.get("error"):
        log.warning("appliance did not answer", extra={"ctx": {**ctx, "err": error}})
        writer.error(f"poll {device.name}", error)
    elif not error:
        log.info("data pushed", extra={"ctx": {**ctx, "points": len(points)}})
    state["error"] = error


def run(config) -> int:
    writer = DryRunWriter() if config.dry_run else InfluxWriter(config)
    if not writer.check():
        log.error("InfluxDB is not reachable", extra={"ctx": {"url": config.influx_url}})
        return 1
    certificate = mint_certificate()
    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())

    def worker(device):
        read, close = make_reader(device, certificate)
        state = {}
        try:
            while not stop.is_set():
                poll(device, read, writer, state)
                stop.wait(config.interval_s(device))
        finally:
            close()

    threads = [threading.Thread(target=worker, args=(d,), name=d.name) for d in config.devices]
    log.info("starting", extra={"ctx": {"devices": [d.name for d in config.devices]}})
    for thread in threads:
        thread.start()
    stop.wait()
    log.info("stopping")
    for thread in threads:
        thread.join(timeout=15)
    writer.close()
    return 0
