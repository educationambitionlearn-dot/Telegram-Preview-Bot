#!/usr/bin/env bash
# Starts the local Bot API server by hand (only needed when
# AUTO_START_API_SERVER=false; otherwise the bot starts it for you).
set -euo pipefail

cd "$(dirname "$0")/.."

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

API_ID="$(get_setting TELEGRAM_API_ID)"
API_HASH="$(get_setting TELEGRAM_API_HASH)"

if [[ -z "$API_ID" || -z "$API_HASH" ]]; then
  echo "Set TELEGRAM_API_ID and TELEGRAM_API_HASH in .env (get them at https://my.telegram.org)." >&2
  exit 1
fi

# Find the server program: custom path, then the project build, then PATH
BIN="$(get_setting TELEGRAM_BOT_API_BIN)"
if [[ -z "$BIN" || ! -x "$BIN" ]]; then
  if [[ -x telegram-bot-api/build/telegram-bot-api ]]; then
    BIN="telegram-bot-api/build/telegram-bot-api"
  elif command -v telegram-bot-api >/dev/null 2>&1; then
    BIN="$(command -v telegram-bot-api)"
  else
    echo "telegram-bot-api not found. Run ./scripts/setup-api-server.sh first." >&2
    exit 1
  fi
fi

# A bare file name would be looked up in PATH, so make it an explicit path
if [[ "$BIN" != */* ]]; then
  BIN="./$BIN"
fi

# Same defaults as the bot
DATA_DIR="$(get_setting LOCAL_API_DATA_DIR)"
DATA_DIR="${DATA_DIR:-${XDG_DATA_HOME:-$HOME/.local/share}/telegram-preview-bot}"

URL="$(get_setting LOCAL_API_URL)"
URL="${URL:-http://127.0.0.1:8081}"
URL="${URL%/}"
PORT="${URL##*:}"

mkdir -p "$DATA_DIR"

echo "Starting Bot API server on port $PORT (files in $DATA_DIR). Press Ctrl+C to stop."
exec "$BIN" \
  --api-id="$API_ID" \
  --api-hash="$API_HASH" \
  --local \
  --http-ip-address=127.0.0.1 \
  --http-port="$PORT" \
  --dir="$DATA_DIR"