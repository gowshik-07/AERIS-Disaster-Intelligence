"""Structured logging setup for AERIS backend."""

import logging
import sys


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure consistent application-wide logging without exposing secrets."""
    logger = logging.getLogger("aeris")
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.setLevel(level)
    return logger


logger = configure_logging()
