import logging
import sys


def configure_logging() -> None:
    root_logger = logging.getLogger()

    if root_logger.handlers:
        return

    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s [%(name)s] %(message)s"
    )

    # start_server.ps1 saves stdout and stderr to separate files, which the
    # dashboard shows as "activity" and "errors". Keep routine lines out of
    # the error log.
    out = logging.StreamHandler(sys.stdout)
    out.addFilter(lambda record: record.levelno < logging.WARNING)

    err = logging.StreamHandler(sys.stderr)
    err.setLevel(logging.WARNING)

    for handler in (out, err):
        handler.setFormatter(formatter)
        root_logger.addHandler(handler)

    root_logger.setLevel(logging.INFO)
