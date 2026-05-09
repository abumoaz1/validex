import asyncio
import asyncpg
from pgvector.asyncpg import register_vector
from app.config import settings

async def test():
    conn = await asyncpg.connect(
        user=settings.postgres_user,
        password=settings.postgres_password,
        database=settings.postgres_db,
        host=settings.postgres_host,
        port=settings.postgres_port,
    )

    await register_vector(conn)

    version = await conn.fetchval("SELECT extversion FROM pg_extension WHERE extname='vector'")
    print(f"pgvector version: {version}")

    row_count = await conn.fetchval("SELECT COUNT(*) FROM api_chunks")
    print(f"api_chunks rows: {row_count}")

    await conn.close()
    print("Database connection: OK")

asyncio.run(test())