"""Logging setup. Application code logs identifiers and exception *types*,
never request bodies, headers, query strings or user-supplied text."""

import logging

FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"


def configure_logging(level: str = "INFO") -> None:
    resolved = getattr(logging, level.strip().upper(), None)
    if not isinstance(resolved, int):
        resolved = logging.INFO
    root = logging.getLogger()
    if not root.handlers:  # don't fight a host application (or the test runner)
        logging.basicConfig(level=resolved, format=FORMAT)
    root.setLevel(resolved)
