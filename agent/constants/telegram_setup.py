"""Vocabulary of the Telegram setup tool (tools/telegram_setup.py)."""

from agent.constants.base import ConstantNamespace


class TelegramSetupText(ConstantNamespace):
    """What the setup tool prints, and what your bot says when it has found you."""

    DESCRIPTION = "Connect your Telegram bot: save its token, find out which Telegram user is you, or set its webhook."
    SECRETS_HELP = "folder the token and ids are kept in (default: secrets)"
    WEBHOOK_HELP = "address of the deployed telegram_webhook function; tells Telegram to deliver messages there"
    ASK_TOKEN = "Bot token from @BotFather (hidden while you paste it): "
    BOT_FOUND = "Your bot is @{}."
    OPEN_LINK = (
        "Open this link where you use Telegram, and press Start. It works once and shows me which user is you:\n"
        "  https://t.me/{bot}?start={code}\n"
        "Waiting (up to {minutes} minutes)..."
    )
    OWNER_FOUND = "Found you: {name}, Telegram user id {user_id}. Only this user may use the agent."
    READY = "All set. Telegram's token and ids are in {}."
    CONNECTED_REPLY = "Connected. I will answer here as soon as the agent is running."
    WEBHOOK_SET = "Telegram now delivers your bot's messages to {}"
    NO_ANSWER = "Nobody opened the link in time. Run this again for a new one."
    MISSING_FILE = "Missing {}. Run python -m tools.telegram_setup first."
    NAME_UNKNOWN = "no name"


class TelegramSetupValue(ConstantNamespace):
    """Fixed values of the setup tool."""

    SECRETS_DIR = "secrets"
    TOKEN_FILE = "telegram_bot_token.txt"
    WEBHOOK_SECRET_FILE = "telegram_webhook_secret.txt"
    USERS_FILE = "telegram_allowed_users.txt"
    CODE_BYTES = 8
    WEBHOOK_SECRET_BYTES = 32
    WAIT_MINUTES = 5
    WAIT_SECONDS = 300.0
    # Each request waits this long for a message; it must stay under Limit.HTTP_TIMEOUT_SECONDS.
    POLL_SECONDS = 10


class TelegramSetupCli(ConstantNamespace):
    """Command-line arguments of the setup tool."""

    SECRETS = "--secrets"
    WEBHOOK = "--webhook"
