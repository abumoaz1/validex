import asyncio
import redis.asyncio as aioredis
from app.config import settings

async def test():
    r = aioredis.from_url(settings.redis_url, decode_responses=True)

    await r.set("test_key", "hello_from_validator")
    value = await r.get("test_key")
    print(f"Redis set/get: {value}")

    await r.delete("test_key")
    await r.aclose()
    print("Redis connection: OK")

asyncio.run(test())