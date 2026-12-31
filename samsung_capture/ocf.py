"""Read an appliance over CoAP-DTLS (refrigerators). GET requests only."""
import datetime
import ipaddress
import logging
import zlib

import cbor2
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from smartthings_local.protocol.auth import CertificateAuth
from smartthings_local.protocol.dtls_probe import probe_dtls_ports
from smartthings_local.protocol.dtls_session import DtlsCoapSession
from smartthings_local.protocol.ocf_discovery import discover_ocf_secure_ports

log = logging.getLogger("samsung_capture")

# The identity Samsung appliances grant access to in their factory ACL. It is
# public; see SmartThings-Local docs/certificates.md.
CLIENT_UUID = "ab0b0ac4-aae9-4958-a04d-8ec36fe1b2f9"
FALLBACK_PORTS = (5684, *range(49152, 49161))
LOCAL_PORT_BASE = 26849
CONTENT = 0x45  # CoAP 2.05


def mint_certificate() -> tuple:
    """A self-signed client certificate carrying CLIENT_UUID, kept in memory only."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([
        x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, f"uuid:{CLIENT_UUID}"),
        x509.NameAttribute(NameOID.COMMON_NAME, f"urn:uuid:{CLIENT_UUID}"),
    ])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=3650))
        .sign(key, hashes.SHA256())
    )
    return (
        cert.public_bytes(serialization.Encoding.PEM).decode(),
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ).decode(),
    )


def local_port(host: str) -> int:
    """A fixed source port per appliance, so reconnects replace the old session
    on the appliance instead of piling up new ones."""
    try:
        offset = int(ipaddress.IPv4Address(host)) & 0xFF
    except ValueError:
        offset = zlib.crc32(host.encode()) & 0xFF
    return LOCAL_PORT_BASE + offset


def find_port(host: str) -> int:
    advertised = discover_ocf_secure_ports(host).ports
    for ports in (advertised, FALLBACK_PORTS):
        if ports:
            port = probe_dtls_ports(host, ports).selected_port
            if port:
                return port
    raise ConnectionError("no DTLS port answered (off, wrong IP, or not an OCF appliance)")


class OcfDevice:
    def __init__(self, host: str, certificate: tuple):
        self.host = host
        self._certificate = certificate
        self._session = None

    def connect(self) -> None:
        session = DtlsCoapSession(
            self.host,
            find_port(self.host),
            auth=CertificateAuth.from_memory(*self._certificate),
            local_port=local_port(self.host),
        )
        try:
            session.connect()
            session.start_reader()
        except Exception:
            session.close()
            raise
        self._session = session

    def close(self) -> None:
        session, self._session = self._session, None
        if session is not None:
            session.close()

    def get(self, href: str, query=()):
        """(CoAP code, decoded body or None)."""
        self._session.pace()
        code, payload = self._session.get(
            href.strip("/").split("/"), query=query, timeout=5.0
        )
        return code, cbor2.loads(payload) if code == CONTENT and payload else None

    def read(self) -> dict:
        """All resources as {href: representation}.

        Each read has its own session: an idle one is dead after about half a
        minute, far less than the time between polls.
        """
        if self._session is None:
            self.connect()
        try:
            return self._read()
        finally:
            self.close()

    def _read(self) -> dict:
        # Appliances such as refrigerators return everything in one batch.
        code, body = self.get("/device/0")
        if isinstance(body, dict) and "links" in body:
            code, body = self.get("/device/0", query=("if=oic.if.b",))
        if isinstance(body, list):
            batch = {
                e["href"]: e["rep"]
                for e in body
                if isinstance(e, dict) and "href" in e and isinstance(e.get("rep"), dict)
            }
            if batch:
                return batch
        raise ConnectionError(f"connected, but /device/0 held no resources (code {code})")
