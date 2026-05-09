import re
import json
import asyncio
from pathlib import Path
from sentence_transformers import SentenceTransformer

import asyncpg
from pgvector.asyncpg import register_vector
from app.config import settings


MODEL_NAME = "all-MiniLM-L6-v2"
_model: SentenceTransformer | None = None


def get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        print(f"Loading embedding model: {MODEL_NAME} ...")
        _model = SentenceTransformer(MODEL_NAME)
        print("Model loaded.")
    return _model


def chunk_markdown(filepath: str) -> list[dict]:
    text = Path(filepath).read_text(encoding="utf-8")
    lines = text.split("\n")

    header_pattern = re.compile(
        r"^##\s+(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\s+(/\S+)",
        re.IGNORECASE
    )

    chunks = []
    current_header = None
    current_method = None
    current_endpoint = None
    current_lines = []

    for line in lines:
        match = header_pattern.match(line)
        if match:
            if current_header and current_lines:
                chunk_text = current_header + "\n" + "\n".join(current_lines)
                if len(chunk_text.strip()) > 50:
                    status_codes = re.findall(r"\b[2-5]\d{2}\b", chunk_text)
                    chunks.append({
                        "endpoint": current_endpoint,
                        "method": current_method.upper(),
                        "chunk_text": chunk_text.strip(),
                        "metadata": {
                            "status_codes": list(set(status_codes))
                        }
                    })
            current_method = match.group(1)
            current_endpoint = match.group(2)
            current_header = line
            current_lines = []
        else:
            current_lines.append(line)

    if current_header and current_lines:
        chunk_text = current_header + "\n" + "\n".join(current_lines)
        if len(chunk_text.strip()) > 50:
            status_codes = re.findall(r"\b[2-5]\d{2}\b", chunk_text)
            chunks.append({
                "endpoint": current_endpoint,
                "method": current_method.upper(),
                "chunk_text": chunk_text.strip(),
                "metadata": {
                    "status_codes": list(set(status_codes))
                }
            })

    return chunks


def generate_embeddings(chunks: list[dict]) -> list[dict]:
    model = get_model()
    texts = [c["chunk_text"] for c in chunks]
    print(f"Generating embeddings for {len(texts)} chunks ...")
    embeddings = model.encode(texts, batch_size=32, show_progress_bar=True)
    for chunk, embedding in zip(chunks, embeddings):
        chunk["embedding"] = embedding.tolist()
    print("Embeddings generated.")
    return chunks


async def insert_chunks(chunks: list[dict]) -> None:
    conn = await asyncpg.connect(
        user=settings.postgres_user,
        password=settings.postgres_password,
        database=settings.postgres_db,
        host=settings.postgres_host,
        port=settings.postgres_port,
    )
    await register_vector(conn)

    await conn.execute("DELETE FROM api_chunks")
    print("Cleared existing chunks.")

    records = [
        (
            c["endpoint"],
            c["method"],
            c["chunk_text"],
            c["embedding"],
            json.dumps(c["metadata"])
        )
        for c in chunks
    ]

    await conn.executemany(
        """
        INSERT INTO api_chunks (endpoint, method, chunk_text, embedding, metadata)
        VALUES ($1, $2, $3, $4::vector, $5::jsonb)
        """,
        records
    )

    count = await conn.fetchval("SELECT COUNT(*) FROM api_chunks")
    print(f"Inserted {count} chunks into pgvector.")
    await conn.close()


async def main():
    print("=== API Doc Ingestion Pipeline ===\n")

    chunks = chunk_markdown("sample_docs/api_docs.md")
    print(f"Parsed {len(chunks)} chunks from markdown.\n")

    chunks = generate_embeddings(chunks)

    await insert_chunks(chunks)

    print("\nIngestion complete.")


if __name__ == "__main__":
    asyncio.run(main())