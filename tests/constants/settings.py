"""Whole sets of made-up settings, as the environment variables of the Cloud Run functions."""

from types import MappingProxyType

from agent.constants.app import EnvVar
from agent.constants.base import ConstantNamespace
from tests.constants.telegram import TelegramSample
from tests.constants.values import SampleValue


class SampleSettings(ConstantNamespace):
    """Settings the webhook and the worker functions run with (nothing real)."""

    WEBHOOKS = MappingProxyType(
        {
            EnvVar.WA_APP_SECRET: SampleValue.APP_SECRET,
            EnvVar.WA_VERIFY_TOKEN: SampleValue.VERIFY_TOKEN,
            EnvVar.ALLOWED_SENDERS: SampleValue.SENDER,
            EnvVar.TELEGRAM_WEBHOOK_SECRET: TelegramSample.WEBHOOK_SECRET,
            EnvVar.TELEGRAM_ALLOWED_USERS: str(TelegramSample.USER_ID),
        }
    )
