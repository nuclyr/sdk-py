from __future__ import annotations

import base64
from collections.abc import AsyncIterator

import httpx

from .types import (
    DataResidency,
    NuclyrConfig,
    PublishResult,
    QueueMessage,
    RoutingStrategy,
    _api_fetch,
)


class QueueClient:
    """
    Queue operations: publish, subscribe (long-poll async iterator), ack.

    Routes to the cheapest / lowest-latency provider (SQS, Pub/Sub, Service Bus).
    """

    def __init__(self, config: NuclyrConfig, http: httpx.AsyncClient) -> None:
        self._config = config
        self._http = http

    def _url(self, path: str) -> str:
        return f"{self._config.api_url}/api/queue{path}"

    def _strategy(self, override: RoutingStrategy | None) -> str | None:
        return override or self._config.default_strategy

    async def publish(
        self,
        topic: str,
        payload: bytes,
        *,
        attributes: dict[str, str] | None = None,
        strategy: RoutingStrategy | None = None,
        data_residency: DataResidency | None = None,
        delay_seconds: int | None = None,
    ) -> PublishResult:
        body: dict = {
            "topic": topic,
            "payload": base64.b64encode(payload).decode(),
        }
        if attributes:
            body["attributes"] = attributes
        if self._strategy(strategy):
            body["strategy"] = self._strategy(strategy)
        if data_residency:
            body["dataResidency"] = data_residency
        if delay_seconds:
            body["delaySeconds"] = delay_seconds

        resp = await _api_fetch(self._http, self._config.api_key, "POST", self._url("/publish"), json=body)
        d = resp.json()
        return PublishResult(message_id=d["messageId"], provider=d["provider"])

    async def subscribe(
        self,
        subscription: str,
        *,
        max_messages: int = 10,
    ) -> AsyncIterator[QueueMessage]:
        """Long-poll the subscription endpoint, yielding messages as they arrive."""
        while True:
            body = {"subscription": subscription, "maxMessages": max_messages}
            resp = await _api_fetch(
                self._http, self._config.api_key, "POST", self._url("/pull"), json=body
            )
            data = resp.json()
            messages: list[dict] = data.get("messages", [])

            if not messages:
                # No messages — yield control briefly then poll again
                import asyncio
                await asyncio.sleep(1)
                continue

            for msg in messages:
                yield QueueMessage(
                    message_id=msg["messageId"],
                    payload=base64.b64decode(msg.get("payload", "")),
                    attributes=msg.get("attributes", {}),
                    published_at=msg.get("publishedAt", ""),
                    delivery_attempt=msg.get("deliveryAttempt", 1),
                )

    async def ack(self, subscription: str, message_ids: list[str]) -> None:
        body = {"subscription": subscription, "messageIds": message_ids}
        await _api_fetch(self._http, self._config.api_key, "POST", self._url("/ack"), json=body)
