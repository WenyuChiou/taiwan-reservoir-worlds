"""A local experiment boundary. Site builds and visitor choices never import a provider."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol


@dataclass(frozen=True)
class Response:
    model_returned: str
    stop: Literal["complete", "refused", "truncated", "schema_failed", "error"]
    content: str = ""
    neurons: float | None = None
    latency_ms: int | None = None
    cached: bool = False

    @property
    def ok(self):
        return self.stop == "complete"


class DecisionProvider(Protocol):
    """One sanitized answer for the exact model, messages and schema in a request."""

    id: str

    def decide(self, request: dict) -> Response: ...
