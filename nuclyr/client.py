from __future__ import annotations

import httpx

from .types import NuclyrConfig
from .storage import StorageClient
from .compute import ComputeClient
from .queue import QueueClient


class Nuclyr:
    """
    Main Nuclyr SDK client.

    Example::

        import asyncio
        from nuclyr import Nuclyr, NuclyrConfig

        async def main():
            nuclyr = Nuclyr(NuclyrConfig(
                api_url="https://app.nuclyr.cloud",
                api_key="nk_live_...",
            ))
            async with nuclyr:
                await nuclyr.storage.upload("my-bucket", "hello.txt", b"hello")

        asyncio.run(main())
    """

    def __init__(self, config: NuclyrConfig) -> None:
        self._config = config
        self._http = httpx.AsyncClient(timeout=30.0)
        self.storage = StorageClient(config, self._http)
        self.compute = ComputeClient(config, self._http)
        self.queue = QueueClient(config, self._http)

    async def close(self) -> None:
        await self._http.aclose()

    async def __aenter__(self) -> "Nuclyr":
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.close()
