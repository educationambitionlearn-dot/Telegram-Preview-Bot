#!/usr/bin/env bash
# Builds the Telegram Bot API server (needed for files over 20 MB).
# run.sh calls this automatically when the server is missing.
# You can also run it by hand: ./scripts/setup-api-server.sh
set -euo pipefail

cd "$(dirname "$0")/.."

BINARY="telegram-bot-api/build/telegram-bot-api"

if [[ -x "$BINARY" ]]; then
  echo "Bot API server is already built."
  exit 0
fi

echo "Setting up the Telegram Bot API server (one time, about 10 minutes)..."

# 1. Build tools
install_build_tools() {
  local sudo_cmd=""
  if [[ $EUID -ne 0 ]] && command -v sudo >/dev/null 2>&1; then
    sudo_cmd="sudo"
  fi

  if command -v apt-get >/dev/null 2>&1; then
    $sudo_cmd apt-get update -qq && \
      $sudo_cmd apt-get install -y -qq make git zlib1g-dev libssl-dev gperf cmake g++
  elif command -v brew >/dev/null 2>&1; then
    brew install gperf cmake openssl
  elif command -v dnf >/dev/null 2>&1; then
    $sudo_cmd dnf install -y make git zlib-devel openssl-devel gperf cmake gcc-c++
  elif command -v pacman >/dev/null 2>&1; then
    $sudo_cmd pacman -S --noconfirm --needed make git zlib openssl gperf cmake gcc
  else
    return 1
  fi
}

echo "Installing build tools..."
if ! install_build_tools; then
  echo "WARNING: could not install the build tools automatically, continuing in case they are already installed."
fi

# 2. Source code
if [[ ! -d telegram-bot-api/.git ]]; then
  git clone --recursive https://github.com/tdlib/telegram-bot-api.git telegram-bot-api
else
  git -C telegram-bot-api submodule update --init --recursive
fi

# 3. Build (fewer parallel jobs on small machines, the build needs a lot of RAM)
cpus="$(nproc 2>/dev/null || sysctl -n hw.ncpu 2>/dev/null || echo 1)"
jobs=$(( cpus < 2 ? cpus : 2 ))
if [[ -r /proc/meminfo ]]; then
  mem_kb="$(awk '/MemTotal/ {print $2}' /proc/meminfo)"
  if (( mem_kb < 3000000 )); then
    jobs=1
  fi
fi

cmake_args=(-DCMAKE_BUILD_TYPE=Release)
if [[ "$(uname)" == "Darwin" ]] && command -v brew >/dev/null 2>&1; then
  cmake_args+=("-DOPENSSL_ROOT_DIR=$(brew --prefix openssl)")
fi

mkdir -p telegram-bot-api/build
cd telegram-bot-api/build
echo "Building with $jobs parallel job(s), please wait..."
cmake "${cmake_args[@]}" ..
cmake --build . --target telegram-bot-api -j "$jobs"
cd ../..

if [[ -x "$BINARY" ]]; then
  echo "Bot API server is ready."
else
  echo "ERROR: the build finished but $BINARY was not created." >&2
  exit 1
fi