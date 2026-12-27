"""Report what each appliance answers: `python -m samsung_capture probe IP...`.

Read-only. The output holds appliance state, so look it over before sharing it.
"""
import socket

from .fridge import rows
from .ocf import OcfDevice, mint_certificate
from .power import PowerDevice

TCP_PORTS = {8001: "TV and soundbar REST", 8888: "older appliance API"}


def tcp_open(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=1.5):
            return True
    except OSError:
        return False


def show(found) -> None:
    for tags, fields in found:
        label = " ".join(tags.values())
        print(f"    {label}: {fields}" if label else f"    {fields}")


def probe(hosts) -> int:
    certificate = mint_certificate()
    for host in hosts:
        print(f"\n== {host}")
        for port, what in TCP_PORTS.items():
            if tcp_open(host, port):
                print(f"  TCP {port} open ({what})")
        if tcp_open(host, 8001):
            try:
                print("  Power:")
                show(PowerDevice(host).read())
            except Exception as err:
                print(f"    failed: {type(err).__name__}: {err}")
        appliance = OcfDevice(host, certificate)
        try:
            resources = appliance.read()
            print(f"  CoAP-DTLS: readable, {len(resources)} resources")
            show(rows(resources))
        except Exception as err:
            print(f"  CoAP-DTLS: not readable ({type(err).__name__}: {err})")
        finally:
            appliance.close()
    return 0
