#!/usr/bin/env bash
# One command to run everything:  ./run.sh
# Installs ffmpeg if it is missing, sets up the virtual environment and
# dependencies on the first run, builds the local Bot API server when
# USE_LOCAL_API=true and it is missing, loads .env and starts the bot.
set -euo pipefail

cd "$(dirname "$0")"

if [[ ! -f .env && -z "${TELEGRAM_BOT_TOKEN:-}" ]]; then
  cp .env.example .env
  echo "Created .env from .env.example."
  echo "Open .env, fill in TELEGRAM_BOT_TOKEN (and the other values you need), then run ./run.sh again."
  exit 1
fi

# Read a setting: the environment wins, then .env
get_setting() {
  local name="$1"
  local value="${!name:-}"
  if [[ -z "$value" && -f .env ]]; then
    value="$(grep -E "^[[:space:]]*${name}=" .env | tail -n 1 | cut -d= -f2- || true)"
    value="${value%% #*}"
    value="$(printf '%s' "$value" | sed -E "s/^[[:space:]]+//; s/[[:space:]]+\$//; s/^[\"']//; s/[\"']\$//")"
  fi
  printf '%s' "$value"
}

is_true() {
  case "$(printf '%s' "$1" | tr '[:upper:]' '[:lower:]')" in
    1|true|yes|on) return 0 ;;
    *) return 1 ;;
  esac
}

# ffmpeg is needed for MP4 previews
install_ffmpeg() {
  local sudo_cmd=""
  if [[ $EUID -ne 0 ]] && command -v sudo >/dev/null 2>&1; then
    sudo_cmd="sudo"
  fi

  if command -v apt-get >/dev/null 2>&1; then
    $sudo_cmd apt-get update -qq && $sudo_cmd apt-get install -y -qq ffmpeg
  elif command -v brew >/dev/null 2>&1; then
    brew install ffmpeg
  elif command -v dnf >/dev/null 2>&1; then
    $sudo_cmd dnf install -y ffmpeg-free
  elif command -v pacman >/dev/null 2>&1; then
    $sudo_cmd pacman -S --noconfirm ffmpeg
  else
    return 1
  fi
}

if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "ffmpeg not found, installing it (needed for MP4 previews)..."
  if install_ffmpeg && command -v ffmpeg >/dev/null 2>&1; then
    echo "ffmpeg installed."
  else
    echo "WARNING: could not install ffmpeg automatically. MP4 previews will fail until you install it (HEIC and JPEG still work)."
  fi
fi

# Mode B (USE_LOCAL_API=true): make sure the Bot API server is built
api_server_installed() {
  local custom
  custom="$(get_setting TELEGRAM_BOT_API_BIN)"
  if [[ -n "$custom" && -x "$custom" ]]; then
    return 0
  fi
  if [[ -x telegram-bot-api/build/telegram-bot-api ]]; then
    return 0
  fi
  command -v telegram-bot-api >/dev/null 2>&1
}

use_local="$(get_setting USE_LOCAL_API)"
auto_start="$(get_setting AUTO_START_API_SERVER)"

if is_true "${use_local:-true}"; then
  if is_true "${auto_start:-true}" && ! api_server_installed; then
    if [[ -z "$(get_setting TELEGRAM_API_ID)" || -z "$(get_setting TELEGRAM_API_HASH)" ]]; then
      echo "ERROR: Mode B needs TELEGRAM_API_ID and TELEGRAM_API_HASH in .env"
      echo "(get them at https://my.telegram.org -> API development tools),"
      echo "or set USE_LOCAL_API=false to use the 20 MB cloud API."
      exit 1
    fi
    if ! ./scripts/setup-api-server.sh; then
      echo "ERROR: could not set up the Bot API server. Fix the error above, or set USE_LOCAL_API=false."
      exit 1
    fi
  fi
fi

# A missing or broken .venv (no activate script) is created again
if [[ ! -f .venv/bin/activate ]]; then
  echo "Creating virtual environment..."
  rm -rf .venv
  if ! python3 -m venv .venv >/dev/null 2>&1; then
    rm -rf .venv
    if command -v apt-get >/dev/null 2>&1; then
      echo "Installing python3-venv..."
      venv_sudo=""
      if [[ $EUID -ne 0 ]] && command -v sudo >/dev/null 2>&1; then
        venv_sudo="sudo"
      fi
      $venv_sudo apt-get update -qq && $venv_sudo apt-get install -y -qq python3-venv || true
    fi
    if ! python3 -m venv .venv; then
      rm -rf .venv
      echo "ERROR: could not create a virtual environment. Install it (Debian/Ubuntu: sudo apt install python3-venv) and run ./run.sh again."
      exit 1
    fi
  fi
fi
# shellcheck disable=SC1091
source .venv/bin/activate

STAMP=".venv/.requirements-installed"
if [[ ! -f "$STAMP" || requirements.txt -nt "$STAMP" ]]; then
  echo "Installing dependencies..."
  pip install -q --upgrade pip
  pip install -q -r requirements.txt
  touch "$STAMP"
fi

exec python -m bot