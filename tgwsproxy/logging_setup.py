from __future__ import annotations

import logging.handlers


_MIN_BYTES = 32 * 1024
_MIN_BACKUPS = 1


def build_log_handler(
    path: str,
    log_max_mb: float = 5,
    backups: int = 1,
) -> logging.handlers.RotatingFileHandler:
    max_bytes = max(_MIN_BYTES, int(log_max_mb * 1024 * 1024))
    backup_count = max(_MIN_BACKUPS, int(backups))
    handler = logging.handlers.RotatingFileHandler(
        path,
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    handler.setFormatter(logging.Formatter(
        "%(asctime)s  %(levelname)-5s  %(name)s  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    ))
    return handler
