import asyncio
from app.db.vector_search import search_chunks


async def main():
    queries = [
        "test user creation with duplicate email",
        "authentication and login errors",
        "checkout payment failure",
    ]

    for query in queries:
        print(f"\nQuery: '{query}'")
        print("-" * 50)
        results = await search_chunks(query, top_k=2)
        for r in results:
            print(f"  [{r['score']:.3f}] {r['method']} {r['endpoint']}")


asyncio.run(main())