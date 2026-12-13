"""In-memory shim for v1 logger.get_logger — stdlib logging only, no files."""
import logging


def get_logger(name: str) -> logging.Logger:
    log = logging.getLogger(f"draiml.{name}")
    log.addHandler(logging.NullHandler())
    return log
