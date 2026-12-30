"""Cloud Tasks implementation of the WorkQueue port."""

from __future__ import annotations

from google.api_core import exceptions as google_exceptions
from google.cloud import tasks_v2

from agent.adapters.google_errors import GoogleApiErrorMapper
from agent.constants.http import ContentType, HttpHeader
from agent.constants.logs import LogStageName
from agent.core.config import ProjectSettings, QueueSettings
from agent.core.decorators import LogStage
from agent.domain.codec import InboundMessageCodec
from agent.domain.models import InboundMessage
from agent.ports.queue import WorkQueue


class CloudTasksQueue(WorkQueue):
    """Hands a new message to the private worker through Cloud Tasks; Cloud Tasks signs the call with an OIDC token and retries it on failure."""

    def __init__(
        self,
        client: tasks_v2.CloudTasksClient,
        project: ProjectSettings,
        settings: QueueSettings,
        codec: InboundMessageCodec,
        errors: GoogleApiErrorMapper,
    ) -> None:
        self._client = client
        self._settings = settings
        self._codec = codec
        self._errors = errors
        self._parent = client.queue_path(project.project, settings.location, settings.queue)

    @LogStage(LogStageName.ENQUEUE)
    def enqueue(self, message: InboundMessage) -> None:
        task = tasks_v2.Task(
            http_request=tasks_v2.HttpRequest(
                http_method=tasks_v2.HttpMethod.POST,
                url=self._settings.worker_url,
                headers={HttpHeader.CONTENT_TYPE: ContentType.JSON},
                body=self._codec.encode(message),
                oidc_token=tasks_v2.OidcToken(
                    service_account_email=self._settings.service_account,
                    audience=self._settings.worker_url,
                ),
            )
        )
        try:
            self._client.create_task(parent=self._parent, task=task)
        except google_exceptions.GoogleAPIError as error:
            raise self._errors.map(error) from error
