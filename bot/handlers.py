import asyncio
import tempfile
from pathlib import Path

from telegram import InputFile, LinkPreviewOptions, Update
from telegram.ext import ContextTypes

from .config import ALLOWED_USER_IDS, PROCESSING_DELAY
from .files import (
    cleanup_python_files,
    delete_local_api_file,
    download_file_with_progress,
)
from .messages import (
    help_text,
    private_text,
    send_as_file_text,
    unsupported_text,
)
from .thumbnails import (
    create_image_thumbnail,
    create_mp4_thumbnail,
    get_file_type,
)


# Only one file is processed at a time
processing_lock = asyncio.Lock()


# ============================================================
# USER RESTRICTION
# ============================================================

def is_allowed_user(update: Update) -> bool:

    if not ALLOWED_USER_IDS:
        return True

    user = update.effective_user

    if not user:
        return False

    return user.id in ALLOWED_USER_IDS


# ============================================================
# COUNTDOWN
# ============================================================

async def run_countdown(
    status_message,
):

    for remaining in range(
        PROCESSING_DELAY,
        0,
        -1,
    ):

        try:

            await status_message.edit_text(
                f"⏳ Next file in {remaining}s..."
            )

        except Exception:
            pass

        await asyncio.sleep(1)

    try:

        await status_message.delete()

    except Exception:
        pass


# ============================================================
# MAIN DOCUMENT HANDLER
# ============================================================

async def handle_document(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):

    if not update.message:
        return

    if update.message.from_user:

        if update.message.from_user.is_bot:
            return

    if not is_allowed_user(update):

        if is_private_chat(update):
            await reply_info(update, private_text())

        return

    document = update.message.document

    if not document:
        return

    file_type = get_file_type(document)

    if file_type is None:

        if is_private_chat(update):
            await reply_info(update, unsupported_text())

        return

    original_name = document.file_name or (
        "video.mp4"
        if file_type == "mp4"
        else "image"
    )

    safe_name = Path(original_name).name

    # ========================================================
    # ONE FILE AT A TIME
    # ========================================================

    async with processing_lock:

        print(f"Received {safe_name}")

        # ====================================================
        # PROCESSING MESSAGE
        # ====================================================

        status_message = await update.message.reply_text(
            "⏳ Bot is processing..."
        )

        # ====================================================
        # TEMP DIRECTORY
        # ====================================================

        temp_dir = Path(
            tempfile.mkdtemp(
                prefix="telegram_preview_"
            )
        )

        original_path = temp_dir / safe_name
        thumbnail_path = temp_dir / "thumbnail.jpg"

        local_api_file_path = None

        try:

            # =================================================
            # GET FILE
            # =================================================

            telegram_file = await document.get_file()

            local_api_file_path = telegram_file.file_path

            # =================================================
            # DOWNLOAD
            # =================================================

            await download_file_with_progress(
                telegram_file,
                original_path,
                status_message,
            )

            # =================================================
            # CREATE THUMBNAIL
            # =================================================

            try:

                await status_message.edit_text(
                    "⏳ Creating preview..."
                )

            except Exception:
                pass

            if file_type == "image":

                create_image_thumbnail(
                    original_path,
                    thumbnail_path,
                )

            elif file_type == "mp4":

                create_mp4_thumbnail(
                    original_path,
                    thumbnail_path,
                )

            # =================================================
            # SENDING
            # =================================================

            try:

                await status_message.edit_text(
                    "📤 Sending..."
                )

            except Exception:
                pass

            # =================================================
            # SEND
            # =================================================

            with (
                open(original_path, "rb") as original_file,
                open(thumbnail_path, "rb") as thumbnail_file,
            ):

                await update.message.reply_document(
                    document=InputFile(
                        original_file,
                        filename=safe_name,
                    ),
                    thumbnail=InputFile(
                        thumbnail_file,
                        filename="thumbnail.jpg",
                    ),
                )

            # =================================================
            # COUNTDOWN
            # =================================================

            await run_countdown(
                status_message
            )

            print(f"Done {safe_name}")

        except Exception as error:

            # =================================================
            # DELETE PROCESSING MESSAGE ON ERROR
            # =================================================

            try:

                await status_message.delete()

            except Exception:
                pass

            print(
                f"ERROR {safe_name}: "
                f"{type(error).__name__}: {error}"
            )

            error_text = (
                f"❌ Could not create a preview "
                f"for `{safe_name}`."
            )

            if "too big" in str(error).lower():

                error_text += (
                    "\nThe file is over the 20 MB limit "
                    "of the standard Bot API."
                )

            try:

                await update.message.reply_text(
                    error_text,
                    parse_mode="Markdown",
                )

            except Exception:
                pass

        finally:

            # =================================================
            # CLEAN PYTHON TEMP FILES
            # =================================================

            cleanup_python_files(
                temp_dir
            )

            # =================================================
            # DELETE LOCAL BOT API FILE
            # =================================================

            delete_local_api_file(
                local_api_file_path
            )


# ============================================================
# ERROR HANDLER
# ============================================================

async def error_handler(
    update: object,
    context: ContextTypes.DEFAULT_TYPE,
):

    print(
        "Telegram error:",
        type(context.error).__name__,
        context.error,
    )


# ============================================================
# INFO REPLIES (text messages, unsupported files, photos/videos)
# ============================================================

def is_private_chat(update: Update) -> bool:

    chat = update.effective_chat

    return chat is not None and chat.type == "private"


async def reply_info(update: Update, text: str):

    try:

        await update.message.reply_text(
            text,
            link_preview_options=LinkPreviewOptions(
                is_disabled=True
            ),
        )

    except Exception as error:

        print(
            f"ERROR sending info message: "
            f"{type(error).__name__}: {error}"
        )


async def handle_text(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):

    if not update.message or not is_private_chat(update):
        return

    user = update.effective_user

    if user is None or user.is_bot:
        return

    if not is_allowed_user(update):
        await reply_info(update, private_text())
        return

    await reply_info(update, help_text())


async def handle_photo_video(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):

    if not update.message or not is_private_chat(update):
        return

    user = update.effective_user

    if user is None or user.is_bot:
        return

    if not is_allowed_user(update):
        await reply_info(update, private_text())
        return

    await reply_info(update, send_as_file_text())