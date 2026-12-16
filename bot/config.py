import os
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Real environment variables (for example GitHub Codespaces secrets)
# take priority over .env, and the .env file is optional
load_dotenv(PROJECT_ROOT / ".env", override=False)


# ============================================================
# CONFIGURATION
# ============================================================

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")

# Comma-separated Telegram user IDs allowed to use the bot.
# Leave ALLOWED_USER_IDS empty in .env to let anyone use it.
try:
    ALLOWED_USER_IDS = {
        int(item)
        for item in os.environ.get("ALLOWED_USER_IDS", "")
        .replace(",", " ")
        .split()
    }
except ValueError:
    raise RuntimeError(
        "ALLOWED_USER_IDS must be numeric Telegram user IDs "
        "separated by commas."
    )

def read_int(name, default, minimum, maximum=None):

    raw = os.environ.get(name, "").strip()

    if not raw:
        return default

    try:
        value = int(raw)
    except ValueError:
        value = None

    if value is None or value < minimum or (
        maximum is not None and value > maximum
    ):

        limits = (
            f"between {minimum} and {maximum}"
            if maximum is not None
            else f"{minimum} or more"
        )

        raise RuntimeError(
            f"{name} must be a whole number {limits}, got {raw!r}."
        )

    return value


# Thumbnail size in pixels (Telegram maximum is 320) and JPEG quality
MAX_THUMB_SIZE = read_int("THUMB_SIZE", 320, 32, 320)
JPEG_QUALITY = read_int("JPEG_QUALITY", 85, 30, 95)

# Ignore files that were sent while the bot was offline
DROP_PENDING_UPDATES = (
    os.environ.get("DROP_PENDING_UPDATES", "true").strip().lower()
    in {"1", "true", "yes", "on"}
)

# How much the bot logs: DEBUG, INFO, WARNING, ERROR
LOG_LEVEL = (
    os.environ.get("LOG_LEVEL", "").strip().upper() or "INFO"
)

if LOG_LEVEL not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
    raise RuntimeError(
        "LOG_LEVEL must be DEBUG, INFO, WARNING or ERROR."
    )
LARGE_IMAGE_SIZE_LIMIT = 17 * 1024 * 1024  # 17 MB
LARGE_IMAGE_THUMB_QUALITY = 30

# Delay in seconds between files during bulk processing (optional, .env)
PROCESSING_DELAY = read_int("PROCESSING_DELAY", 10, 0)


# ============================================================
# TELEGRAM BOT API MODE
# ============================================================

# true  = local Bot API server (files up to 2 GB)
# false = Telegram cloud API (files up to 20 MB, no server needed)
USE_LOCAL_API = (
    os.environ.get("USE_LOCAL_API", "true").strip().lower()
    in {"1", "true", "yes", "on"}
)

LOCAL_API_URL = (
    os.environ.get("LOCAL_API_URL", "").strip()
    or "http://127.0.0.1:8081"
).rstrip("/")


# ============================================================
# LOCAL TELEGRAM BOT API
# ============================================================

# The local server's working folder (its --dir). The Bot API server always
# creates a folder named after the bot token inside it, and that name cannot
# be changed. So by default it lives OUTSIDE the project:
#   ~/.local/share/telegram-preview-bot/
# Set LOCAL_API_DATA_DIR in .env to use another location.
_data_home = Path(
    os.environ.get("XDG_DATA_HOME", "").strip()
    or Path.home() / ".local" / "share"
)

LOCAL_API_ROOT = Path(
    os.environ.get("LOCAL_API_DATA_DIR", "").strip()
    or _data_home / "telegram-preview-bot"
)

if not LOCAL_API_ROOT.is_absolute():
    LOCAL_API_ROOT = PROJECT_ROOT / LOCAL_API_ROOT

if USE_LOCAL_API and BOT_TOKEN:
    LOCAL_BOT_FOLDER = LOCAL_API_ROOT / BOT_TOKEN
else:
    LOCAL_BOT_FOLDER = None


# ============================================================
# LOCAL SERVER AUTO-START
# ============================================================

# When USE_LOCAL_API is true the bot starts (and stops) the local
# Bot API server by itself, so only one terminal is needed.
AUTO_START_API_SERVER = (
    os.environ.get("AUTO_START_API_SERVER", "true").strip().lower()
    in {"1", "true", "yes", "on"}
)

TELEGRAM_API_ID = os.environ.get("TELEGRAM_API_ID", "").strip()
TELEGRAM_API_HASH = os.environ.get("TELEGRAM_API_HASH", "").strip()

# Delete the local server's files (token folder, database files, log)
# when the bot stops normally. Only things the server created are removed.
CLEAN_SERVER_DATA_ON_EXIT = (
    os.environ.get("CLEAN_SERVER_DATA_ON_EXIT", "true").strip().lower()
    in {"1", "true", "yes", "on"}
)

# Optional: path to the telegram-bot-api binary. By default the bot looks
# in telegram-bot-api/build/ inside the project, then on your PATH.
TELEGRAM_BOT_API_BIN = os.environ.get("TELEGRAM_BOT_API_BIN", "").strip()