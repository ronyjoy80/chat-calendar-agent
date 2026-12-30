"""Values for the webhook tests: subscription check inputs and hand-made payload pieces."""

from types import MappingProxyType

from agent.constants.base import ConstantNamespace
from agent.constants.whatsapp import WebhookParam


class WebhookSample(ConstantNamespace):
    """Subscription check values and odd inputs."""

    CHALLENGE = "1158201444"
    OTHER_MODE = "unsubscribe"
    NON_ASCII_SIGNATURE = "sha256=éé"
    QUERY_KEYS = MappingProxyType(
        {"mode": WebhookParam.MODE, "token": WebhookParam.VERIFY_TOKEN, "challenge": WebhookParam.CHALLENGE}
    )
    OTHER_OBJECT = b'{"object": "page", "entry": []}'
    NOT_JSON = b"<html>not json</html>"
    IMAGE_TYPE = "image"
    BAD_TIMESTAMP = "not-a-time"
