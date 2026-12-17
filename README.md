# Telegram Preview Bot

Adds a thumbnail preview to files that Telegram can't preview on its own.

Send a file as a *document* (Attach → File) and the bot sends it back, unchanged, with a preview thumbnail.

**Try it:** [@my_preview_bot](https://t.me/my_preview_bot). It works for files up to 20 MB and may be offline at times. Need bigger files? Run your own copy (see below).

| Format | Extensions |
|---|---|
| HEIC / HEIF images | `.heic` `.heif` |
| JPEG images | `.jpg` `.jpeg` |
| MP4 videos | `.mp4` |

Text messages, `/start` and unsupported files get a short reply that explains how the bot works. Edit the texts in [`bot/messages.py`](bot/messages.py). To support more formats, see [`bot/thumbnails.py`](bot/thumbnails.py).

## Quick start (files up to 20 MB)

You need Linux or macOS, Python 3.10+ and a bot token from [@BotFather](https://t.me/BotFather). `./run.sh` installs [ffmpeg](https://ffmpeg.org/) (for MP4 previews) if it is missing.

```bash
git clone https://github.com/ra8in/telegram-preview-bot.git
cd telegram-preview-bot
./run.sh
```

The first run creates `.env` and stops. Fill it in, then run `./run.sh` again. The virtual environment and dependencies are set up automatically.

```
TELEGRAM_BOT_TOKEN=your_token
ALLOWED_USER_IDS=your_telegram_id    # get it from @userinfobot
USE_LOCAL_API=false
```

## Run in GitHub Codespaces

No install and no fork needed. Open the repo straight in a codespace:

1. On the repo page click **Code → Codespaces → Create codespace on main**. Python and ffmpeg are set up for you.
2. Add your token as a secret: GitHub **Settings → Codespaces → Secrets** → `TELEGRAM_BOT_TOKEN` (and `ALLOWED_USER_IDS`), with access to this repo. Or create a `.env` as above. Secrets take priority over `.env`.
3. In the codespace terminal run `./run.sh`.

Want to change the code and keep your changes? **Fork** the repo first (top right) and open the codespace from your fork. If you commit from a codespace opened here, GitHub creates the fork for you. To get new updates later, open your fork on GitHub and click **Sync fork → Update branch**, then run `git pull` in your codespace.

A codespace stops after about 30 minutes of inactivity and the bot goes offline with it, so use this for testing and a VPS or your own machine for 24/7.

## Big files (up to 2 GB)

1. In `.env` set `USE_LOCAL_API=true` and add `TELEGRAM_API_ID` and `TELEGRAM_API_HASH` from <https://my.telegram.org> → API development tools.
2. Run `./run.sh`.

That's all. The first time, `./run.sh` builds the [Telegram Bot API server](https://github.com/tdlib/telegram-bot-api) for you (about 10 minutes, it may ask for your `sudo` password to install build tools). After that it starts the server with the bot and stops it when you press `Ctrl+C`.

Already used this bot token without a local server? Log it out of the cloud API once, then wait about 10 minutes:

```bash
set -a; source .env; set +a
curl "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/logOut"
```

## Settings

Everything is explained in [`.env.example`](.env.example): access list, mode, delay between files, thumbnail size and quality, logging. Rarely needed extras: `AUTO_START_API_SERVER`, `CLEAN_SERVER_DATA_ON_EXIT`, `LOCAL_API_DATA_DIR`, `TELEGRAM_BOT_API_BIN`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Permission denied` on `run.sh` | `chmod +x run.sh` |
| Bot doesn't reply at all | It may be offline: check the logs. In groups it only handles supported files |
| "This bot is private" | Your Telegram ID isn't in `ALLOWED_USER_IDS` |
| `Telegram rejected the bot token` | Get a fresh token from @BotFather and update `.env` and your Codespaces secret (the secret wins over `.env`) |
| Server setup fails | Read the error, or build it yourself with the [official guide](https://tdlib.github.io/telegram-bot-api/build.html), or set `USE_LOCAL_API=false` |
| File too large | Over 20 MB needs the big-files setup above |

## Security

- Keep your token and API hash in `.env` (git-ignored). Never share them.
- If a token leaks, revoke it: @BotFather → `/mybots` → your bot → API Token → Revoke.
- Set `ALLOWED_USER_IDS` so only you can use the bot. Everyone else gets a "This bot is private" reply.

## License

[MIT](LICENSE) © Rabin Katel