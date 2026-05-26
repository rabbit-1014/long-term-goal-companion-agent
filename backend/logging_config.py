from __future__ import annotations

import logging
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LOG_FILE = PROJECT_ROOT / "logs" / "app.log"
LOGGER_ROOT_NAME = "companion"
_HANDLER_MARKER = "_companion_file_handler"


def setup_logging(log_file: str | Path | None = None) -> None:
    """Configure the project logger with a single file handler."""
    target = Path(log_file) if log_file is not None else DEFAULT_LOG_FILE
    target.parent.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger(LOGGER_ROOT_NAME)
    logger.setLevel(logging.INFO)
    logger.propagate = False

    for handler in list(logger.handlers):
        if getattr(handler, _HANDLER_MARKER, False):
            logger.removeHandler(handler)
            handler.close()

    handler = logging.FileHandler(target, encoding="utf-8")
    setattr(handler, _HANDLER_MARKER, True)
    handler.setLevel(logging.INFO)
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
    )
    logger.addHandler(handler)


def get_logger(name: str) -> logging.Logger:
    """Return a namespaced logger, configuring the default file if needed."""
    root_logger = logging.getLogger(LOGGER_ROOT_NAME)
    if not any(getattr(handler, _HANDLER_MARKER, False) for handler in root_logger.handlers):
        setup_logging()
    return logging.getLogger(f"{LOGGER_ROOT_NAME}.{name}")
