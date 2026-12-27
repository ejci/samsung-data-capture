"""JSON lines on stdout, in the same shape as the other capture apps (Loki-ready)."""
import json
import logging
import os
import sys
from datetime import datetime, timezone

SERVICE = "samsung-data-capture"


class JsonFormatter(logging.Formatter):
    def format(self, record):
        line = {
            "level": record.levelname.lower(),
            "time": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "service": SERVICE,
            "msg": record.getMessage(),
            **getattr(record, "ctx", {}),
        }
        return json.dumps(line, default=str)


def setup() -> logging.Logger:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    log = logging.getLogger("samsung_capture")
    log.handlers[:] = [handler]
    name = os.getenv("SAMSUNG_LOG_LEVEL", "info").upper()
    log.setLevel(getattr(logging, name, logging.INFO))
    log.propagate = False
    return log
