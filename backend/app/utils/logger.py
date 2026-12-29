"""Application logging. Keep manuscripts and model payloads out of log files."""
import logging
import sys


def setup_logger(name="storyforge", level=logging.INFO):
    root = logging.getLogger("storyforge")
    if not root.handlers:
        stream = logging.StreamHandler(sys.stderr)
        stream.setFormatter(logging.Formatter("%(levelname)s %(name)s %(message)s"))
        root.addHandler(stream)
        root.propagate = False
    root.setLevel(level)
    return logging.getLogger(name)


def get_logger(name="storyforge"):
    return logging.getLogger(name)
