import asyncpg
from app.db.database import get_pool
from sentence_transformers import SentenceTransformer

MODEL_NAME = "all-MiniLM-L6-v2"
_model: SentenceTransformer | None = None


def get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model


async def search_chunks(
    query: str,
    top_k: int = 5,
    method_filter: str | None = None
) -> list[dict]:
    model = get_model()
    query_embedding = model.encode(query).tolist()

    pool = await get_pool()
    async with pool.acquire() as conn:
        if method_filter:
            rows = await conn.fetch(
                """
                SELECT
                    endpoint,
                    method,
                    chunk_text,
                    metadata,
                    1 - (embedding <=> $1::vector) AS score
                FROM api_chunks
                WHERE method = $2
                ORDER BY embedding <=> $1::vector
                LIMIT $3
                """,
                query_embedding,
                method_filter.upper(),
                top_k
            )
        else:
            rows = await conn.fetch(
                """
                SELECT
                    endpoint,
                    method,
                    chunk_text,
                    metadata,
                    1 - (embedding <=> $1::vector) AS score
                FROM api_chunks
                ORDER BY embedding <=> $1::vector
                LIMIT $2
                """,
                query_embedding,
                top_k
            )

    return [dict(row) for row in rows]