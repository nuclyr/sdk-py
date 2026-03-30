from __future__ import annotations

from typing import Literal

import httpx


# ── Public types ──────────────────────────────────────────────────────────────

Provider = Literal["aws", "gcp", "azure"]
RoutingStrategy = Literal["cost", "latency", "compliance"]
DataResidency = Literal["india", "any"]


class NuclyrConfig:
    """Configuration for the Nuclyr SDK client."""

    def __init__(
        self,
        api_url: str,
        api_key: str,
        *,
        default_strategy: RoutingStrategy | None = None,
    ) -> None:
        self.api_url = api_url.rstrip("/")
        self.api_key = api_key
        self.default_strategy = default_strategy


class NuclyrError(Exception):
    """Raised by all SDK methods on a non-2xx API response."""

    def __init__(self, message: str, status: int, code: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code

    def __repr__(self) -> str:  # pragma: no cover
        return f"NuclyrError(status={self.status}, code={self.code!r}, message={str(self)!r})"


# ── Storage types ─────────────────────────────────────────────────────────────


class ObjectMeta:
    def __init__(
        self,
        key: str,
        provider: Provider,
        region: str,
        size_bytes: int,
        etag: str,
        last_modified: str,
    ) -> None:
        self.key = key
        self.provider = provider
        self.region = region
        self.size_bytes = size_bytes
        self.etag = etag
        self.last_modified = last_modified


class DownloadResult:
    def __init__(self, data: bytes, meta: ObjectMeta) -> None:
        self.data = data
        self.meta = meta


class ListResult:
    def __init__(self, objects: list[ObjectMeta], next_page_token: str | None) -> None:
        self.objects = objects
        self.next_page_token = next_page_token


PresignOperation = Literal["get", "put"]


# ── Compute types ─────────────────────────────────────────────────────────────

JobState = Literal["pending", "running", "completed", "failed", "cancelled"]


class RunResult:
    def __init__(
        self,
        job_id: str,
        result: bytes,
        provider: Provider,
        region: str,
        duration_ms: int,
    ) -> None:
        self.job_id = job_id
        self.result = result
        self.provider = provider
        self.region = region
        self.duration_ms = duration_ms


class JobStatus:
    def __init__(
        self,
        job_id: str,
        state: JobState,
        provider: Provider,
        region: str,
        started_at: str | None = None,
        completed_at: str | None = None,
        error_message: str | None = None,
    ) -> None:
        self.job_id = job_id
        self.state = state
        self.provider = provider
        self.region = region
        self.started_at = started_at
        self.completed_at = completed_at
        self.error_message = error_message


class LogEntry:
    def __init__(self, timestamp: str, level: str, message: str) -> None:
        self.timestamp = timestamp
        self.level = level
        self.message = message


class ListJobsResult:
    def __init__(self, jobs: list[JobStatus], next_page_token: str | None) -> None:
        self.jobs = jobs
        self.next_page_token = next_page_token


# ── Queue types ───────────────────────────────────────────────────────────────


class PublishResult:
    def __init__(self, message_id: str, provider: Provider) -> None:
        self.message_id = message_id
        self.provider = provider


class QueueMessage:
    def __init__(
        self,
        message_id: str,
        payload: bytes,
        attributes: dict[str, str],
        published_at: str,
        delivery_attempt: int,
    ) -> None:
        self.message_id = message_id
        self.payload = payload
        self.attributes = attributes
        self.published_at = published_at
        self.delivery_attempt = delivery_attempt


# ── Internal helper ───────────────────────────────────────────────────────────


async def _api_fetch(
    client: httpx.AsyncClient,
    api_key: str,
    method: str,
    url: str,
    *,
    json: object | None = None,
    content: bytes | None = None,
    headers: dict[str, str] | None = None,
) -> httpx.Response:
    merged_headers: dict[str, str] = {
        "X-Api-Key": api_key,
        "Content-Type": "application/json",
    }
    if headers:
        merged_headers.update(headers)

    resp = await client.request(
        method,
        url,
        json=json,
        content=content,
        headers=merged_headers,
    )

    if not resp.is_success:
        try:
            body = resp.json()
            message = body.get("message", f"API error {resp.status_code}")
            code = body.get("code", "UNKNOWN")
        except Exception:
            message = f"API error {resp.status_code}"
            code = "UNKNOWN"
        raise NuclyrError(message, resp.status_code, code)

    return resp
