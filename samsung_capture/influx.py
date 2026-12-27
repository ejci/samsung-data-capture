"""InfluxDB 2 writer. Writes are synchronous, so nothing is buffered at shutdown."""
import logging

from influxdb_client import InfluxDBClient, Point
from influxdb_client.client.write_api import SYNCHRONOUS

from .logger import SERVICE

log = logging.getLogger("samsung_capture")


def build_points(device, rows) -> list:
    points = []
    for tags, fields in rows:
        point = Point(f"samsung_{device.type}").tag("device", device.name)
        for key, value in tags.items():
            point.tag(key, value)
        for key, value in fields.items():
            point.field(key, value)
        points.append(point)
    return points


class InfluxWriter:
    def __init__(self, config):
        self._bucket = config.influx_bucket
        self._client = InfluxDBClient(
            url=config.influx_url, token=config.influx_token, org=config.influx_org, timeout=10_000
        )
        self._api = self._client.write_api(write_options=SYNCHRONOUS)

    def check(self) -> bool:
        return self._client.ping()

    def write(self, points) -> None:
        self._api.write(bucket=self._bucket, record=points)

    def error(self, context: str, message: str) -> None:
        point = (
            Point("application_errors")
            .tag("service", SERVICE)
            .tag("context", context)
            .field("message", message)
        )
        try:
            self.write([point])
        except Exception as err:
            log.warning("could not record error", extra={"ctx": {"err": str(err)}})

    def close(self) -> None:
        self._client.close()


class DryRunWriter:
    def check(self) -> bool:
        return True

    def write(self, points) -> None:
        for point in points:
            log.info("dry run", extra={"ctx": {"line": point.to_line_protocol()}})

    def error(self, context: str, message: str) -> None:
        pass

    def close(self) -> None:
        pass
