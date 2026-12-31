import cbor2
import pytest
from cryptography import x509

from samsung_capture import ocf


class FakeSession:
    def __init__(self, answers):
        self.answers, self.closed = answers, False

    def pace(self):
        pass

    def get(self, path, query=(), timeout=0):
        answer = self.answers["/" + "/".join(path)]
        if isinstance(answer, Exception):
            raise answer
        return (0x45, cbor2.dumps(answer)) if answer is not None else (0x84, b"")

    def close(self):
        self.closed = True


def device(answers):
    d = ocf.OcfDevice("10.0.0.2", ("c", "k"))
    d._session = FakeSession(answers)
    return d


def test_batch_read():
    d = device({"/device/0": [{"href": "/device/0"}, {"href": "/door/cooler/0", "rep": {"openState": "Close"}}]})
    assert d.read() == {"/door/cooler/0": {"openState": "Close"}}


def test_session_is_not_kept_between_reads():
    d = device({"/device/0": [{"href": "/a", "rep": {}}]})
    session = d._session
    d.read()
    assert session.closed and d._session is None


def test_empty_batch_is_an_error():
    with pytest.raises(ConnectionError):
        device({"/device/0": None}).read()


def test_failure_drops_the_session():
    d = device({"/device/0": OSError("gone")})
    session = d._session
    with pytest.raises(OSError):
        d.read()
    assert session.closed and d._session is None


def test_certificate_carries_the_identity():
    cert, _ = ocf.mint_certificate()
    subject = x509.load_pem_x509_certificate(cert.encode()).subject.rfc4514_string()
    assert f"uuid:{ocf.CLIENT_UUID}" in subject
