import logging
import re
import sys
from typing import Any

import structlog


_SAFE_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")
_SENSITIVE_FIELDS = {"password", "token", "api_key", "authorization", "secret"}
_configured = False


class DynamicStdoutHandler(logging.StreamHandler):
    def emit(self, record: logging.LogRecord) -> None:
        self.stream = sys.stdout
        super().emit(record)


def safe_device_id(value: str) -> str:
    return value if _SAFE_ID_PATTERN.fullmatch(value) else "***"


def validate_request_id(value: str | None) -> str | None:
    if value is not None and _SAFE_ID_PATTERN.fullmatch(value):
        return value
    return None


def redact_sensitive_fields(
    _logger: Any,
    _method_name: str,
    event_dict: dict[str, Any],
) -> dict[str, Any]:
    for key in event_dict:
        if key.lower() in _SENSITIVE_FIELDS:
            event_dict[key] = "***"
    return event_dict


def configure_logging() -> None:
    global _configured
    if _configured:
        return

    timestamp = structlog.processors.TimeStamper(fmt="iso", utc=True)
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            timestamp,
            redact_sensitive_fields,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            timestamp,
            redact_sensitive_fields,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
        ],
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.processors.JSONRenderer(),
        ],
    )
    root_logger = logging.getLogger()
    if not any(
        getattr(handler, "_netpulse_structlog_handler", False)
        for handler in root_logger.handlers
    ):
        handler = DynamicStdoutHandler()
        handler.setFormatter(formatter)
        setattr(handler, "_netpulse_structlog_handler", True)
        root_logger.addHandler(handler)
    root_logger.setLevel(logging.INFO)
    _configured = True