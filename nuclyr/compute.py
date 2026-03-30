from __future__ import annotations

import base64

import httpx

from .types import (
    DataResidency,
    JobState,
    JobStatus,
    ListJobsResult,
    LogEntry,
    NuclyrConfig,
    RunResult,
    RoutingStrategy,
    _api_fetch,
)


class ComputeClient:
    """
    Compute operations: run, getStatus, cancel, listJobs, getLogs.

    Executes serverless functions on the cheapest / lowest-latency provider.
    """

    def __init__(self, config: NuclyrConfig, http: httpx.AsyncClient) -> None:
        self._config = config
        self._http = http

    def _url(self, path: str) -> str:
        return f"{self._config.api_url}/api/compute{path}"

    def _strategy(self, override: RoutingStrategy | None) -> str | None:
        return override or self._config.default_strategy

    async def run(
        self,
        function_name: str,
        payload: bytes,
        *,
        strategy: RoutingStrategy | None = None,
        data_residency: DataResidency | None = None,
        memory_mb: int | None = None,
        timeout_seconds: int | None = None,
        env: dict[str, str] | None = None,
    ) -> RunResult:
        body: dict = {
            "functionName": function_name,
            "payload": base64.b64encode(payload).decode(),
        }
        if self._strategy(strategy):
            body["strategy"] = self._strategy(strategy)
        if data_residency:
            body["dataResidency"] = data_residency
        if memory_mb:
            body["memoryMb"] = memory_mb
        if timeout_seconds:
            body["timeoutSeconds"] = timeout_seconds
        if env:
            body["env"] = env

        resp = await _api_fetch(self._http, self._config.api_key, "POST", self._url("/run"), json=body)
        d = resp.json()
        return RunResult(
            job_id=d["jobId"],
            result=base64.b64decode(d.get("result", "")),
            provider=d["provider"],
            region=d["region"],
            duration_ms=d.get("durationMs", 0),
        )

    async def get_status(self, job_id: str) -> JobStatus:
        resp = await _api_fetch(
            self._http, self._config.api_key, "GET", self._url(f"/jobs/{job_id}")
        )
        return _parse_job_status(resp.json())

    async def cancel(self, job_id: str) -> None:
        await _api_fetch(
            self._http, self._config.api_key, "POST", self._url(f"/jobs/{job_id}/cancel"), json={}
        )

    async def list_jobs(
        self,
        *,
        function_name: str | None = None,
        state_filter: JobState | None = None,
        max_results: int | None = None,
        page_token: str | None = None,
    ) -> ListJobsResult:
        params: dict = {}
        if function_name:
            params["functionName"] = function_name
        if state_filter:
            params["stateFilter"] = state_filter
        if max_results:
            params["maxResults"] = max_results
        if page_token:
            params["pageToken"] = page_token

        url = self._url("/jobs")
        if params:
            from urllib.parse import urlencode
            url = f"{url}?{urlencode(params)}"

        resp = await _api_fetch(self._http, self._config.api_key, "GET", url)
        data = resp.json()
        return ListJobsResult(
            jobs=[_parse_job_status(j) for j in data.get("jobs", [])],
            next_page_token=data.get("nextPageToken"),
        )

    async def get_logs(
        self,
        job_id: str,
        *,
        tail_lines: int | None = None,
    ) -> list[LogEntry]:
        url = self._url(f"/jobs/{job_id}/logs")
        if tail_lines:
            url = f"{url}?tailLines={tail_lines}"

        resp = await _api_fetch(self._http, self._config.api_key, "GET", url)
        data = resp.json()
        return [LogEntry(e["timestamp"], e["level"], e["message"]) for e in data.get("entries", [])]


def _parse_job_status(d: dict) -> JobStatus:
    return JobStatus(
        job_id=d["jobId"],
        state=d["state"],
        provider=d["provider"],
        region=d["region"],
        started_at=d.get("startedAt"),
        completed_at=d.get("completedAt"),
        error_message=d.get("errorMessage"),
    )
