"""Logging configuration: file + console, created once."""
import logging
from logging.handlers import RotatingFileHandler

from config.settings import DATA_DIR, LOG_FILE

_CONFIGURED = False


def get_logger(name="equipsales"):
    global _CONFIGURED
    logger = logging.getLogger("equipsales")
    if not _CONFIGURED:
        logger.setLevel(logging.INFO)
        fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            fh = RotatingFileHandler(LOG_FILE, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
            fh.setFormatter(fmt)
            logger.addHandler(fh)
        except OSError:  # read-only location: console only
            pass
        sh = logging.StreamHandler()
        sh.setFormatter(fmt)
        logger.addHandler(sh)
        logger.propagate = False
        _CONFIGURED = True
    return logger if name == "equipsales" else logger.getChild(name)
