import logging
from logging.handlers import RotatingFileHandler

from core.paths import APP_NAME, get_log_dir, is_packaged


def is_frozen():
    return is_packaged()


LOG_DIR = get_log_dir()
LOG_DIR.mkdir(parents=True, exist_ok=True)

LOG_FILE = LOG_DIR / f"{APP_NAME}.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    handlers=[
        RotatingFileHandler(
            LOG_FILE,
            maxBytes=5 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        ),
        logging.StreamHandler(),
    ],
)


def get_logger(name: str):
    return logging.getLogger(name)
