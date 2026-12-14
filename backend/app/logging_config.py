import logging
import re

from app.config import get_settings

_KEY = re.compile(r"sk-or-[A-Za-z0-9_\-]+")
_BEARER = re.compile(r"Bearer\s+\S+", re.IGNORECASE)


class RedactFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:
            return True
        key = get_settings().caimex_api_key
        if key:
            message = message.replace(key, "[redacted]")
        other = get_settings().openai_compatible_api_key
        if other:
            message = message.replace(other, "[redacted]")
        smtp = get_settings().smtp_password
        if smtp:
            message = message.replace(smtp, "[redacted]")
        message = _KEY.sub("[redacted]", message)
        message = _BEARER.sub("Bearer [redacted]", message)
        record.msg = message
        record.args = ()
        return True


def configure_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    redact = RedactFilter()
    logging.getLogger().addFilter(redact)
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)
