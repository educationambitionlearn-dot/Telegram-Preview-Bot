import logging

from telegram.error import InvalidToken, NetworkError
from telegram.ext import (
    Application,
    MessageHandler,
    filters,
)
from telegram.request import HTTPXRequest

from .config import (
    ALLOWED_USER_IDS,
    BOT_TOKEN,
    DROP_PENDING_UPDATES,
    LOCAL_API_URL,
    LOG_LEVEL,
    USE_LOCAL_API,
)
from .handlers import (
    error_handler,
    handle_document,
    handle_photo_video,
    handle_text,
)
from .server import (
    clean_local_api_data,
    start_local_api_server,
    stop_local_api_server,
)


# ============================================================
# LOGGING (the bot token is never printed)
# ============================================================

class TokenRedactingFormatter(logging.Formatter):

    def format(self, record):

        text = super().format(record)

        if BOT_TOKEN:
            text = text.replace(BOT_TOKEN, "<bot token hidden>")

        return text


def setup_logging():

    handler = logging.StreamHandler()

    handler.setFormatter(
        TokenRedactingFormatter(
            "%(asctime)s %(levelname)s %(name)s: %(message)s"
        )
    )

    logging.basicConfig(
        level=getattr(logging, LOG_LEVEL),
        handlers=[handler],
    )

    # httpx logs every request URL (it contains the token) at INFO level
    if LOG_LEVEL != "DEBUG":
        for name in ("httpx", "httpcore"):
            logging.getLogger(name).setLevel(logging.WARNING)


# ============================================================
# START BOT
# ============================================================

def main():

    if not BOT_TOKEN:

        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN environment variable "
            "is not set. Copy .env.example to .env "
            "and fill it in."
        )

    setup_logging()

    # ========================================================
    # LOCAL BOT API SERVER (started automatically if needed)
    # ========================================================

    try:

        server_process = start_local_api_server()

    except RuntimeError as error:

        print(f"ERROR: {error}")

        raise SystemExit(1)

    clean_exit = False

    try:

        builder = (
            Application.builder()
            .token(BOT_TOKEN)
        )

        if USE_LOCAL_API:

            builder = (
                builder
                .base_url(
                    f"{LOCAL_API_URL}/bot"
                )
                .base_file_url(
                    f"{LOCAL_API_URL}/file/bot"
                )
            )

        application = (
            builder

            .get_updates_request(
                HTTPXRequest(
                    connect_timeout=30,
                    read_timeout=300,
                    write_timeout=300,
                    pool_timeout=30,
                )
            )

            .request(
                HTTPXRequest(
                    connect_timeout=30,
                    read_timeout=300,
                    write_timeout=300,
                    pool_timeout=30,
                )
            )

            .build()
        )

        application.add_handler(
            MessageHandler(
                filters.Document.ALL,
                handle_document,
            )
        )

        # Replies for text messages and compressed photos/videos (private chats)
        application.add_handler(
            MessageHandler(
                filters.TEXT & filters.ChatType.PRIVATE,
                handle_text,
            )
        )

        application.add_handler(
            MessageHandler(
                (filters.PHOTO | filters.VIDEO)
                & filters.ChatType.PRIVATE,
                handle_photo_video,
            )
        )

        application.add_error_handler(
            error_handler
        )

        print("Preview Bot")

        if USE_LOCAL_API:
            print(f"Mode: local Bot API at {LOCAL_API_URL}")
        else:
            print("Mode: Telegram cloud API (20 MB file limit)")

        if not ALLOWED_USER_IDS:
            print(
                "WARNING: ALLOWED_USER_IDS is empty, "
                "anyone can use this bot."
            )

        print("Bot is running... (Ctrl+C to stop)")

        try:

            application.run_polling(
                drop_pending_updates=DROP_PENDING_UPDATES
            )

            clean_exit = True

        except KeyboardInterrupt:

            # Ctrl+C during startup is a normal way to stop
            clean_exit = True

        except InvalidToken:

            # The library error text contains the token, so print our own
            print(
                "ERROR: Telegram rejected the bot token. "
                "Check TELEGRAM_BOT_TOKEN in .env "
                "(revoked or copied incompletely?)."
            )

            raise SystemExit(1)

        except NetworkError as error:

            print(f"ERROR: Could not reach the Bot API: {error}")

            if USE_LOCAL_API:
                print(
                    f"Is the local server running at "
                    f"{LOCAL_API_URL}? Or set USE_LOCAL_API=false."
                )

            raise SystemExit(1)

    finally:

        stop_local_api_server(server_process)

        # Only clean up a server this run started itself, and only after
        # a normal stop (on errors the log is kept for debugging)
        if clean_exit and server_process is not None:
            clean_local_api_data()