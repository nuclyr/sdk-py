# nuclyr (Python SDK)

Python SDK for the [Nuclyr](https://nuclyr.cloud) multi-cloud platform.

## Install

```bash
pip install nuclyr
```

Requires Python 3.11+.

## Quick start

```python
import asyncio
from nuclyr import Nuclyr, NuclyrConfig

async def main():
    nuclyr = Nuclyr(NuclyrConfig(
        api_url="https://app.nuclyr.cloud",
        api_key="nk_live_...",
    ))
    async with nuclyr:
        # Storage
        meta = await nuclyr.storage.upload("my-bucket", "hello.txt", b"hello world")
        print(meta.provider, meta.region)

        result = await nuclyr.storage.download("my-bucket", "hello.txt")
        print(result.data)

        # Compute
        job = await nuclyr.compute.run("my-function", b'{"input": 42}')
        print(job.job_id, job.duration_ms)

        # Queue
        pub = await nuclyr.queue.publish("orders", b'{"order_id": "123"}')
        print(pub.message_id)

asyncio.run(main())
```

## Configuration

| Parameter | Description |
|---|---|
| `api_url` | Nuclyr API base URL |
| `api_key` | API key from the dashboard (`nk_live_…`) |
| `default_strategy` | `"cost"` \| `"latency"` \| `"compliance"` |

## Development

```bash
pip install -e ".[dev]"
pytest
```
