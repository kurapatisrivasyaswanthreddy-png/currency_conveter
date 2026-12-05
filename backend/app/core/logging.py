"""Logging setup: one readable line per event, written to the terminal."""

import logging


def configure_logging(level: str = "INFO") -> None:
    logging.basicConfig(
        level=level.upper(),
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        force=True,
    )
    # httpx logs every request at INFO; keep it quieter unless debugging.
    logging.getLogger("httpx").setLevel(logging.WARNING)
