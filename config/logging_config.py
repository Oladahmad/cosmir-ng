"""Consistent, file-backed logging for collection and processing runs."""

from __future__ import annotations

import logging
from pathlib import Path


LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"


def configure_logging(log_dir: Path, level: str = "INFO") -> logging.Logger:
    """Configure the CoSMIR-NG logger once and return it."""
    log_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("cosmir_ng")
    logger.setLevel(getattr(logging, level))
    logger.propagate = False
    if logger.handlers:
        return logger
    formatter = logging.Formatter(LOG_FORMAT)
    console = logging.StreamHandler()
    console.setFormatter(formatter)
    file_handler = logging.FileHandler(log_dir / "cosmir_ng.log", encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(console)
    logger.addHandler(file_handler)
    return logger
