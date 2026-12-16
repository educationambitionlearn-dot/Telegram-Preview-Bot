"""Sequential job queue: download -> thumbnail -> send back."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import re
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from telegram import Document, Message
from telegram.error import BadRequest, RetryAfter, TelegramError

from .config import Config
from .thumbnails import Kind, make_thumbnail

log = logging.getLogger(__name__)

_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")
MAX_SEND_ATTEMPTS = 3


@dataclass
class Job:
    message: Message
    document: Document
    kind: Kind
    filename: str
    status: Message


def safe_filename(name: Optional[str], kind: Kind) -> str:
    """Strip any path and control characters from a user-supplied file name."""
    cleaned = _CONTROL_CHARS.sub("", Path(name or "").name).strip()
    if cleaned in {"", ".", ".."}:
        cleaned = "image.heic" if kind == "heic" else "video.mp4"
    return cleaned[:200]


async def _edit(message: Message, text: str) -> None:
    try:
        await message.edit_text(text)
    except TelegramError as error:
        log.debug("Could not edit status message: %s", error)


async def _delete(message: Message) -> None:
    try:
        await message.delete()
    except TelegramError as error:
        log.debug("Could not delete status message: %s", error)


def _seconds(value) -> float:
    return value.total_seconds() if hasattr(value, "total_seconds") else float(value)


class Processor:
    """Processes one file at a time, in the order received."""

    def __init__(self, config: Config) -> None:
        self.config = config
        self._queue: asyncio.Queue[Job] = asyncio.Queue(maxsize=config.max_queue)
        self._busy = False
        self._task: Optional[asyncio.Task] = None

    # ---- lifecycle -------------------------------------------------------

    def start(self) -> None:
        self._task = asyncio.create_task(self._run(), name="job-worker")

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task

    # ---- public API ------------------------------------------------------

    def submit(self, job: Job) -> int:
        """Queue a job. Returns how many jobs are ahead of it.

        Raises asyncio.QueueFull when the queue is at capacity.
        """
        ahead = self._queue.qsize() + (1 if self._busy else 0)
        self._queue.put_nowait(job)
        return ahead

    # ---- worker ----------------------------------------------------------

    async def _run(self) -> None:
        while True:
            job = await self._queue.get()
            self._busy = True
            try:
                await self._process(job)
            except asyncio.CancelledError:
                raise
            except Exception:  # never let the worker die
                log.exception("Unexpected error while processing %s", job.filename)
            finally:
                self._busy = False
                self._queue.task_done()

            # Pause between files to stay clear of Telegram flood limits.
            if not self._queue.empty():
                await asyncio.sleep(self.config.processing_delay)

    async def _process(self, job: Job) -> None:
        log.info("Processing %s", job.filename)
        work_dir = Path(tempfile.mkdtemp(prefix="heicbot_"))
        api_file: Optional[str] = None

        try:
            await _edit(job.status, "⏳ Downloading…")
            telegram_file = await job.document.get_file()
            api_file = telegram_file.file_path

            source = work_dir / job.filename
            await self._fetch(telegram_file, source)

            await _edit(job.status, "⏳ Creating preview…")
            thumbnail = work_dir / "thumbnail.jpg"
            await make_thumbnail(
                job.kind, source, thumbnail,
                self.config.thumb_size, self.config.jpeg_quality,
            )

            await _edit(job.status, "📤 Sending…")
            await self._send(job, source, thumbnail)

            await _delete(job.status)
            log.info("Done: %s", job.filename)

        except BadRequest as error:
            if "too big" in str(error).lower():
                text = (
                    f"❌ {job.filename} is too large for the standard Bot API "
                    "(20 MB limit). The bot owner needs to run a local Bot API server."
                )
            else:
                log.exception("Telegram rejected a request for %s", job.filename)
                text = f"❌ Could not create a preview for {job.filename}."
            await self._fail(job, text)
        except Exception:
            log.exception("Failed to process %s", job.filename)
            await self._fail(job, f"❌ Could not create a preview for {job.filename}.")
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)
            self._remove_api_file(api_file)

    # ---- steps -----------------------------------------------------------

    async def _fetch(self, telegram_file, destination: Path) -> None:
        file_path = telegram_file.file_path
        if not file_path:
            raise RuntimeError("Telegram did not return a file path.")

        if not self.config.use_local_api:
            await telegram_file.download_to_drive(custom_path=destination)
            return

        # A local Bot API server returns an absolute path on disk.
        source = Path(file_path)
        if not source.is_absolute() or not source.is_file():
            raise FileNotFoundError(
                f"Local Bot API file not found: {file_path}. The bot and the Bot API "
                "server must run on the same machine, and LOCAL_API_DATA_DIR must "
                "match the server's --dir."
            )

        if self._inside_api_dir(source):
            # Moving frees the server's copy and is instant on the same disk.
            await asyncio.to_thread(shutil.move, str(source), str(destination))
        else:
            await asyncio.to_thread(shutil.copyfile, source, destination)

    async def _send(self, job: Job, source: Path, thumbnail: Path) -> None:
        for attempt in range(1, MAX_SEND_ATTEMPTS + 1):
            try:
                # With local_mode on, PTB hands the server a file:// path, so
                # large videos are never loaded into memory.
                await job.message.reply_document(
                    document=source,
                    thumbnail=thumbnail,
                    caption=job.message.caption,
                    caption_entities=job.message.caption_entities,
                )
                return
            except RetryAfter as error:
                if attempt == MAX_SEND_ATTEMPTS:
                    raise
                wait = _seconds(error.retry_after) + 1
                log.warning("Flood control: waiting %.0fs before retrying", wait)
                await asyncio.sleep(wait)

    async def _fail(self, job: Job, text: str) -> None:
        try:
            await job.status.edit_text(text)
        except TelegramError:
            with contextlib.suppress(TelegramError):
                await job.message.reply_text(text)

    # ---- local Bot API file safety --------------------------------------

    def _inside_api_dir(self, path: Path) -> bool:
        try:
            return path.resolve().is_relative_to(self.config.api_data_dir)
        except (OSError, RuntimeError):
            return False

    def _remove_api_file(self, file_path: Optional[str]) -> None:
        """Delete the server's downloaded copy, but only inside its data dir."""
        if not (self.config.use_local_api and file_path):
            return
        path = Path(file_path)
        if not path.is_absolute() or not self._inside_api_dir(path):
            return
        with contextlib.suppress(OSError):
            if path.is_file():
                path.unlink()
