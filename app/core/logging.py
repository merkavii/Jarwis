"""Structured logging setup for JARVIS using structlog and standard logging."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

import structlog

from app.core.config import LoggingConfig


def configure_logging(config: LoggingConfig, project_root: Path) -> None:
    """Configure root stdlib logging and structlog processors."""
    log_dir = Path(config.log_dir)
    if not log_dir.is_absolute():
        log_dir = project_root / log_dir
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "jarvis.log"

    level = getattr(logging, config.level.upper(), logging.INFO)

    handlers: list[logging.Handler] = [
        RotatingFileHandler(
            log_file,
            maxBytes=5 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        ),
    ]

    # Console handler only writes WARNING+ during interactive CLI use unless debug requested,
    # keeping rich terminal output clean while retaining full INFO logs in logs/jarvis.log.
    stream_handler = logging.StreamHandler()
    stream_handler.setLevel(level if level <= logging.DEBUG else logging.WARNING)
    handlers.append(stream_handler)

    logging.basicConfig(
        format="%(message)s",
        level=level,
        handlers=handlers,
        force=True,
    )

    renderer: Any = (
        structlog.processors.JSONRenderer()
        if config.json_format
        else structlog.dev.ConsoleRenderer(colors=False)
    )

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> Any:
    """Return a structured logger bound with the given component name."""
    return structlog.get_logger(name)
