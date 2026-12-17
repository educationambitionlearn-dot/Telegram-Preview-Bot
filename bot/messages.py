from .config import USE_LOCAL_API


# ============================================================
# MESSAGES SENT BY THE BOT
# Edit the texts here. If you fork the project, change REPO_URL.
# ============================================================

REPO_URL = "https://github.com/ra8in/Telegram-Preview-Bot"

SUPPORTED_FORMATS = (
    "• HEIC / HEIF images\n"
    "• JPEG images\n"
    "• MP4 videos"
)


def help_text():
    """How the bot works (sent for text messages, /start and /help)."""

    text = (
        "👋 I add a preview thumbnail to your files.\n\n"
        "Send me a file as a document (Attach → File) "
        "and I'll send it back, unchanged, with a preview:\n"
        f"{SUPPORTED_FORMATS}\n\n"
    )

    if USE_LOCAL_API:
        text += (
            "I work with files up to 2 GB.\n\n"
            f"The bot is open source:\n{REPO_URL}"
        )
    else:
        text += (
            "I work with files up to 20 MB. "
            "Need bigger files (up to 2 GB)? "
            "The bot is open source, so you can run your own copy:\n"
            f"{REPO_URL}"
        )

    return text


def unsupported_text():
    """Sent when someone sends a file type the bot can't preview."""

    return (
        "❌ Sorry, I can't make a preview for this type of file.\n\n"
        + help_text()
    )


def send_as_file_text():
    """Sent when someone sends a compressed photo or video."""

    return (
        "📎 Please send it as a file (Attach → File), "
        "not as a photo or video.\n\n"
        + help_text()
    )


def private_text():
    """Sent to people who are not in ALLOWED_USER_IDS."""

    return (
        "🔒 This bot is private.\n\n"
        "It's open source, so you can run your own copy:\n"
        f"{REPO_URL}"
    )