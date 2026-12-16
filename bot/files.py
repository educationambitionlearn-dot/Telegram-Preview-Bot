import asyncio
import shutil
from pathlib import Path

from .config import USE_LOCAL_API, LOCAL_BOT_FOLDER


# ============================================================
# LOCAL BOT API FILE PATH
# ============================================================

def get_local_api_file_path(file_path_from_api):

    if not file_path_from_api:
        return None

    if LOCAL_BOT_FOLDER is None:
        return None

    returned_path = Path(file_path_from_api)

    if returned_path.is_absolute():
        local_path = returned_path
    else:
        local_path = LOCAL_BOT_FOLDER / returned_path

    try:

        local_path = local_path.resolve()
        bot_folder = LOCAL_BOT_FOLDER.resolve()

        local_path.relative_to(bot_folder)

    except (ValueError, RuntimeError):

        print(
            f"ERROR: Refusing to delete unsafe path: "
            f"{local_path}"
        )

        return None

    return local_path


# ============================================================
# DELETE LOCAL BOT API FILE
# ============================================================

def delete_local_api_file(file_path_from_api):

    if not file_path_from_api:
        return

    local_path = get_local_api_file_path(
        file_path_from_api
    )

    if local_path is None:
        return

    try:

        if local_path.exists() and local_path.is_file():
            local_path.unlink()

    except Exception as error:

        print(
            f"ERROR deleting local API file: "
            f"{type(error).__name__}: {error}"
        )


# ============================================================
# CLEAN PYTHON TEMPORARY FILES
# ============================================================

def cleanup_python_files(
    temp_dir: Path,
):

    try:

        if temp_dir.exists():

            shutil.rmtree(
                temp_dir,
                ignore_errors=True,
            )

    except Exception as error:

        print(
            f"ERROR cleaning temporary files: "
            f"{type(error).__name__}: {error}"
        )


# ============================================================
# DOWNLOAD FILE WITH REAL PROGRESS
# ============================================================

async def download_file_with_progress(
    telegram_file,
    destination: Path,
    status_message,
):

    file_path = telegram_file.file_path

    if not file_path:
        raise RuntimeError(
            "Telegram did not provide a file path."
        )

    # ========================================================
    # CLOUD BOT API (no local server, files up to 20 MB)
    # ========================================================

    if not USE_LOCAL_API:

        await telegram_file.download_to_drive(
            custom_path=destination
        )

        return

    # ========================================================
    # LOCAL BOT API FILE
    # ========================================================

    source_path = get_local_api_file_path(
        file_path
    )

    if source_path and source_path.exists():

        total_size = source_path.stat().st_size

        downloaded = 0
        last_percentage = -1
        last_update = 0

        loop = asyncio.get_running_loop()

        with (
            open(source_path, "rb") as source,
            open(destination, "wb") as output,
        ):

            while True:

                chunk = await loop.run_in_executor(
                    None,
                    source.read,
                    1024 * 1024,
                )

                if not chunk:
                    break

                await loop.run_in_executor(
                    None,
                    output.write,
                    chunk,
                )

                downloaded += len(chunk)

                if total_size > 0:

                    percentage = int(
                        downloaded * 100 / total_size
                    )

                    now = loop.time()

                    if (
                        percentage >= last_percentage + 5
                        or now - last_update >= 1
                        or percentage >= 100
                    ):

                        last_percentage = percentage
                        last_update = now

                        try:

                            await status_message.edit_text(
                                f"⏳ Downloading... {percentage}%"
                            )

                        except Exception:
                            pass

        return

    # ========================================================
    # FALLBACK: DOWNLOAD THROUGH API URL
    # ========================================================

    raise RuntimeError(
        f"Local Telegram file not found: {file_path}"
    )