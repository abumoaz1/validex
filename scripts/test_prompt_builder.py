import asyncio
from app.db.vector_search import search_chunks
from app.workers.prompt_builder import build_prompt


async def main():
    query = "Generate a test for duplicate email registration returning 409"
    chunks = await search_chunks(query, top_k=3)
    prompt = build_prompt(query, chunks)

    print("=== FINAL PROMPT PREVIEW (first 1000 chars) ===\n")
    print(prompt[:1000])
    print("\n...")
    print(f"\nTotal prompt length: {len(prompt)} characters")


asyncio.run(main())