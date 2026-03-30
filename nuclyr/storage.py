from __future__ import annotations

import base64
from typing import TYPE_CHECKING

import httpx

from .types import (
    DataResidency,
    DownloadResult,
    ListResult,
    NuclyrConfig,
    ObjectMeta,
    PresignOperation,
    RoutingStrategy,
    _api_fetch,
)

if TYPE_CHECKING:
    pass


class StorageClient:
    """
    Storage operations: upload, download, delete, list, presign, metadata.

    Routes to the cheapest / lowest-latency / most-compliant provider
    based on the configured strategy.
    """

    def __init__(self, config: NuclyrConfig, http: httpx.AsyncClient) -> None:
        self._config = config
        self._http = http

    def _url(self, path: str) -> str:
        return f"{self._config.api_url}/api/storage{path}"

    def _strategy(self, override: RoutingStrategy | None) -> str | None:
        return override or self._config.default_strategy

    async def upload(
        self,
        bucket: str,
        key: str,
        content: bytes,
        *,
        strategy: RoutingStrategy | None = None,
        data_residency: DataResidency | None = None,
        account_id: str | None = None,
        region: str | None = None,
    ) -> ObjectMeta:
        body: dict = {
            "bucket": bucket,
            "key": key,
            "content": base64.b64encode(content).decode(),
        }
        if self._strategy(strategy):
            body["strategy"] = self._strategy(strategy)
        if data_residency:
            body["dataResidency"] = data_residency
        if account_id:
            body["accountId"] = account_id
        if region:
            body["region"] = region

        resp = await _api_fetch(self._http, self._config.api_key, "POST", self._url("/upload"), json=body)
        return _parse_object_meta(resp.json())

    async def download(
        self,
        bucket: str,
        key: str,
        *,
        account_id: str | None = None,
        region: str | None = None,
    ) -> DownloadResult:
        body: dict = {"bucket": bucket, "key": key}
        if account_id:
            body["accountId"] = account_id
        if region:
            body["region"] = region

        resp = await _api_fetch(self._http, self._config.api_key, "POST", self._url("/download"), json=body)
        data = resp.json()
        return DownloadResult(
            data=base64.b64decode(data["content"]),
            meta=_parse_object_meta(data["meta"]),
        )

    async def delete(
        self,
        bucket: str,
        key: str,
        *,
        account_id: str | None = None,
        region: str | None = None,
    ) -> None:
        body: dict = {"bucket": bucket, "key": key}
        if account_id:
            body["accountId"] = account_id
        if region:
            body["region"] = region

        await _api_fetch(self._http, self._config.api_key, "POST", self._url("/delete"), json=body)

    async def list(
        self,
        bucket: str,
        *,
        prefix: str | None = None,
        max_keys: int | None = None,
        page_token: str | None = None,
        account_id: str | None = None,
        region: str | None = None,
    ) -> ListResult:
        body: dict = {"bucket": bucket}
        if prefix:
            body["prefix"] = prefix
        if max_keys:
            body["maxKeys"] = max_keys
        if page_token:
            body["pageToken"] = page_token
        if account_id:
            body["accountId"] = account_id
        if region:
            body["region"] = region

        resp = await _api_fetch(self._http, self._config.api_key, "POST", self._url("/list"), json=body)
        data = resp.json()
        return ListResult(
            objects=[_parse_object_meta(o) for o in data.get("objects", [])],
            next_page_token=data.get("nextPageToken"),
        )

    async def metadata(
        self,
        bucket: str,
        key: str,
        *,
        account_id: str | None = None,
        region: str | None = None,
    ) -> ObjectMeta:
        body: dict = {"bucket": bucket, "key": key}
        if account_id:
            body["accountId"] = account_id
        if region:
            body["region"] = region

        resp = await _api_fetch(self._http, self._config.api_key, "POST", self._url("/metadata"), json=body)
        return _parse_object_meta(resp.json())

    async def presign(
        self,
        bucket: str,
        key: str,
        operation: PresignOperation,
        ttl_seconds: int = 3600,
        *,
        account_id: str | None = None,
        region: str | None = None,
    ) -> str:
        body: dict = {
            "bucket": bucket,
            "key": key,
            "operation": operation,
            "ttlSeconds": ttl_seconds,
        }
        if account_id:
            body["accountId"] = account_id
        if region:
            body["region"] = region

        resp = await _api_fetch(self._http, self._config.api_key, "POST", self._url("/presign"), json=body)
        return resp.json()["url"]


# ── Helpers ───────────────────────────────────────────────────────────────────


def _parse_object_meta(d: dict) -> ObjectMeta:
    from .types import ObjectMeta

    return ObjectMeta(
        key=d["key"],
        provider=d["provider"],
        region=d["region"],
        size_bytes=d.get("sizeBytes", 0),
        etag=d.get("etag", ""),
        last_modified=d.get("lastModified", ""),
    )
