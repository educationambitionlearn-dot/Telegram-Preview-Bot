import os
import shutil
import socket
import subprocess
import time
from pathlib import Path
from urllib.parse import urlparse

from .config import (
    AUTO_START_API_SERVER,
    CLEAN_SERVER_DATA_ON_EXIT,
    LOCAL_BOT_FOLDER,
    LOCAL_API_ROOT,
    LOCAL_API_URL,
    PROJECT_ROOT,
    TELEGRAM_API_HASH,
    TELEGRAM_API_ID,
    TELEGRAM_BOT_API_BIN,
    USE_LOCAL_API,
)


STARTUP_TIMEOUT = 30

LOG_FILE = LOCAL_API_ROOT / "server.log"


# ============================================================
# HELPERS
# ============================================================

def _host_and_port():

    parsed = urlparse(LOCAL_API_URL)

    return parsed.hostname or "127.0.0.1", parsed.port or 8081


def _port_is_open(host, port):

    try:

        with socket.create_connection((host, port), timeout=0.5):
            return True

    except OSError:
        return False


def _find_binary():

    candidates = []

    if TELEGRAM_BOT_API_BIN:

        custom = Path(TELEGRAM_BOT_API_BIN)

        if not custom.is_absolute():
            custom = PROJECT_ROOT / custom

        candidates.append(custom)

    candidates.append(
        PROJECT_ROOT
        / "telegram-bot-api"
        / "build"
        / "telegram-bot-api"
    )

    for candidate in candidates:

        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)

    return shutil.which("telegram-bot-api")


def _log_tail(lines=10):

    try:

        text = LOG_FILE.read_text(errors="replace")

    except OSError:
        return ""

    return "\n".join(text.strip().splitlines()[-lines:])


# ============================================================
# START / STOP
# ============================================================

def start_local_api_server():
    """Start the local Bot API server if it is needed and not running.

    Returns the process, or None when nothing was started.
    """

    if not (USE_LOCAL_API and AUTO_START_API_SERVER):
        return None

    host, port = _host_and_port()

    if _port_is_open(host, port):

        print(
            f"Local Bot API server already running "
            f"at {LOCAL_API_URL}, using it."
        )

        return None

    if host not in {"127.0.0.1", "localhost"}:
        return None

    if not TELEGRAM_API_ID or not TELEGRAM_API_HASH:

        raise RuntimeError(
            "TELEGRAM_API_ID and TELEGRAM_API_HASH are not set in .env "
            "(get them at https://my.telegram.org), or set "
            "USE_LOCAL_API=false to use the 20 MB cloud API."
        )

    binary = _find_binary()

    if not binary:

        raise RuntimeError(
            "telegram-bot-api binary not found. Run ./run.sh (it builds the "
            "server for you), or set USE_LOCAL_API=false to use the 20 MB "
            "cloud API."
        )

    LOCAL_API_ROOT.mkdir(parents=True, exist_ok=True)

    print("Starting local Bot API server...")

    with open(LOG_FILE, "wb") as log_file:

        process = subprocess.Popen(
            [
                binary,
                f"--api-id={TELEGRAM_API_ID}",
                f"--api-hash={TELEGRAM_API_HASH}",
                "--local",
                "--http-ip-address=127.0.0.1",
                f"--http-port={port}",
                f"--dir={LOCAL_API_ROOT}",
            ],
            stdin=subprocess.DEVNULL,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            start_new_session=(os.name == "posix"),
        )

    deadline = time.monotonic() + STARTUP_TIMEOUT

    while time.monotonic() < deadline:

        if process.poll() is not None:

            raise RuntimeError(
                f"The Bot API server stopped right after starting "
                f"(exit code {process.returncode}). "
                f"Last log lines ({LOG_FILE}):\n{_log_tail()}"
            )

        if _port_is_open(host, port):

            print("Local Bot API server is ready.")

            return process

        time.sleep(0.2)

    stop_local_api_server(process)

    raise RuntimeError(
        f"The Bot API server did not start within {STARTUP_TIMEOUT} "
        f"seconds. See {LOG_FILE}"
    )


def stop_local_api_server(process):

    if process is None or process.poll() is not None:
        return

    process.terminate()

    try:

        process.wait(timeout=10)

    except subprocess.TimeoutExpired:

        process.kill()
        process.wait()

    print("Local Bot API server stopped.")


# ============================================================
# CLEAN UP SERVER FILES
# ============================================================

# Files the Bot API server creates directly inside its working folder
SERVER_DATABASE_FILES = ("tqueue.binlog", "webhooks_db.binlog")


def clean_local_api_data():
    """Remove what the local server left behind (call after it has stopped).

    Only known names are deleted: the bot's token folder, the server's
    database files and its log. The working folder itself is removed only
    if it is empty afterwards.
    """

    if not (USE_LOCAL_API and CLEAN_SERVER_DATA_ON_EXIT):
        return

    targets = [LOCAL_BOT_FOLDER, LOG_FILE]

    targets += [LOCAL_API_ROOT / name for name in SERVER_DATABASE_FILES]

    for target in targets:

        if target is None:
            continue

        try:

            if target.is_dir():
                shutil.rmtree(target)

            elif target.exists():
                target.unlink()

        except OSError as error:

            print(f"WARNING: could not remove {target.name}: {error}")

    try:

        LOCAL_API_ROOT.rmdir()

    except OSError:
        pass  # not empty or already gone: leave it

    print("Local server files cleaned up.")