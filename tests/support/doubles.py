"""Stand-ins for the client libraries the adapters call (urllib opener, Firestore, Cloud Tasks, Gemini, Calendar, Flask)."""

from __future__ import annotations

import time
from collections.abc import Mapping
from types import SimpleNamespace
from typing import Any
from unittest import mock

from tests.constants.checks import PatchTarget


class NoSleep:
    """Context manager that turns time.sleep into a no-op, so retry tests run instantly."""

    def __init__(self) -> None:
        self._patch = mock.patch.object(time, PatchTarget.SLEEP)

    def __enter__(self) -> mock.MagicMock:
        return self._patch.__enter__()

    def __exit__(self, *exc_info: Any) -> None:
        self._patch.__exit__(*exc_info)


class FakeHttpResponse:
    """A urllib response holding fixed bytes."""

    def __init__(self, data: bytes) -> None:
        self._data = data

    def read(self, size: int = -1) -> bytes:
        return self._data if size < 0 else self._data[:size]

    def __enter__(self) -> FakeHttpResponse:
        return self

    def __exit__(self, *exc_info: Any) -> None:
        return None


class FakeOpener:
    """A urllib opener that plays back set outcomes (bytes or an exception); the last one repeats."""

    def __init__(self, *outcomes: bytes | BaseException) -> None:
        self._outcomes = list(outcomes)
        self.requests: list[Any] = []

    def open(self, request: Any, timeout: float | None = None) -> FakeHttpResponse:
        self.requests.append(request)
        outcome = self._outcomes.pop(0) if len(self._outcomes) > 1 else self._outcomes[0]
        if isinstance(outcome, BaseException):
            raise outcome
        return FakeHttpResponse(outcome)


class FakeGraph:
    """Stands in for GraphHttpClient: records posts, answers media lookups and downloads."""

    def __init__(self, meta: Mapping[str, Any] | None = None, data: bytes = bytes()) -> None:
        self.meta = dict(meta or {})
        self.data = data
        self.downloads: list[tuple[str, object]] = []
        self.posts: list[tuple[str, dict[str, Any]]] = []
        self.lookups: list[str] = []

    def post_json(self, path: str, body: Mapping[str, Any]) -> dict[str, Any]:
        self.posts.append((path, dict(body)))
        return {}

    def get_json(self, path: str) -> dict[str, Any]:
        self.lookups.append(path)
        return self.meta

    def get_audio(self, url: str, stated_size: object) -> bytes:
        self.downloads.append((url, stated_size))
        return self.data


class FakeBot:
    """Stands in for TelegramBotClient: records calls, answers them from `results`, refuses the methods in `errors`."""

    def __init__(
        self,
        results: Mapping[str, Any] | None = None,
        data: bytes = bytes(),
        errors: Mapping[str, Exception] | None = None,
    ) -> None:
        self.results = dict(results or {})
        self.data = data
        self.errors = dict(errors or {})
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.downloads: list[tuple[str, object]] = []

    def call(self, method: str, parameters: Mapping[str, Any]) -> Any:
        self.calls.append((method, dict(parameters)))
        if method in self.errors:
            raise self.errors[method]
        return self.results.get(method, True)

    def get_audio(self, file_path: str, stated_size: object) -> bytes:
        self.downloads.append((file_path, stated_size))
        return self.data

    def sent(self, method: str) -> list[dict[str, Any]]:
        """The parameters of every call to `method`."""
        return [parameters for called, parameters in self.calls if called == method]


class FakeSnapshot:
    """A Firestore document snapshot."""

    def __init__(self, data: dict[str, Any] | None) -> None:
        self.exists = data is not None
        self._data = data

    def to_dict(self) -> dict[str, Any] | None:
        return None if self._data is None else dict(self._data)


class FakeDocument:
    """A Firestore document reference over a shared dict; create() refuses an existing document."""

    def __init__(self, store: FakeFirestore, key: str) -> None:
        self._store = store
        self.key = key

    def create(self, data: Mapping[str, Any]) -> None:
        self._store.fail_if_told()
        if self.key in self._store.documents:
            raise self._store.already_exists
        self._store.documents[self.key] = dict(data)

    def delete(self) -> None:
        self._store.fail_if_told()
        self._store.documents.pop(self.key, None)

    def set(self, fields: Mapping[str, Any], merge: bool = False) -> None:
        self._store.fail_if_told()
        current = self._store.documents.get(self.key, {}) if merge else {}
        self._store.documents[self.key] = {**current, **fields}

    def get(self) -> FakeSnapshot:
        self._store.fail_if_told()
        return FakeSnapshot(self._store.documents.get(self.key))


class FakeFirestore:
    """A Firestore client with one in-memory collection; `error` makes every call fail."""

    def __init__(self, already_exists: Exception) -> None:
        self.already_exists = already_exists
        self.documents: dict[str, dict[str, Any]] = {}
        self.collections: list[str] = []
        self.error: Exception | None = None

    def collection(self, name: str) -> FakeFirestore:
        self.collections.append(name)
        return self

    def document(self, key: str) -> FakeDocument:
        return FakeDocument(self, key)

    def fail_if_told(self) -> None:
        if self.error is not None:
            raise self.error


class FakeTasksClient:
    """A Cloud Tasks client that records created tasks."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.created: list[tuple[str, Any]] = []

    def queue_path(self, project: str, location: str, queue: str) -> str:
        return PatchTarget.QUEUE_PATH.format(project, location, queue)

    def create_task(self, parent: str, task: Any) -> Any:
        if self.error is not None:
            raise self.error
        self.created.append((parent, task))
        return task


class FakeGenaiModels:
    """The `models` part of a google-genai client: answers generate_content with set text or an error."""

    def __init__(self, *outcomes: str | None | Exception) -> None:
        self._outcomes = list(outcomes)
        self.calls: list[dict[str, Any]] = []

    def generate_content(self, **kwargs: Any) -> SimpleNamespace:
        self.calls.append(kwargs)
        outcome = self._outcomes.pop(0) if len(self._outcomes) > 1 else self._outcomes[0]
        if isinstance(outcome, Exception):
            raise outcome
        return SimpleNamespace(text=outcome)


class FakeGenaiClient:
    """A google-genai client holding FakeGenaiModels."""

    def __init__(self, *outcomes: str | None | Exception) -> None:
        self.models = FakeGenaiModels(*outcomes)


class FakeCalendarRequest:
    """One prepared Calendar API call; execute() returns the set answer or raises it."""

    def __init__(self, outcome: Any) -> None:
        self._outcome = outcome

    def execute(self) -> Any:
        if isinstance(self._outcome, BaseException):
            raise self._outcome
        return self._outcome


class FakeCalendarService:
    """The Calendar API client: events().insert / patch / delete / list, playing back set outcomes."""

    def __init__(self, *outcomes: Any) -> None:
        self._outcomes = list(outcomes)
        self.calls: list[dict[str, Any]] = []

    def events(self) -> FakeCalendarService:
        return self

    def insert(self, **kwargs: Any) -> FakeCalendarRequest:
        return self._next(kwargs)

    def delete(self, **kwargs: Any) -> FakeCalendarRequest:
        return self._next(kwargs)

    def patch(self, **kwargs: Any) -> FakeCalendarRequest:
        return self._next(kwargs)

    def list(self, **kwargs: Any) -> FakeCalendarRequest:
        return self._next(kwargs)

    def _next(self, kwargs: dict[str, Any]) -> FakeCalendarRequest:
        self.calls.append(kwargs)
        outcome = self._outcomes.pop(0) if len(self._outcomes) > 1 else self._outcomes[0]
        return FakeCalendarRequest(outcome)


class FakeFrameworkRequest:
    """The parts of a Flask request that FrameworkRequestReader reads."""

    def __init__(self, method: str, body: bytes, headers: Mapping[str, str], args: Mapping[str, str]) -> None:
        self.method = method
        self._body = body
        self.headers = dict(headers)
        self.args = dict(args)

    def get_data(self, cache: bool = True) -> bytes:
        return self._body
