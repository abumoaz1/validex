import tiktoken

MAX_CONTEXT_TOKENS = 2800
ENCODING = tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    return len(ENCODING.encode(text))


def build_prompt(query: str, chunks: list[dict]) -> str:
    system_prompt = """You are an expert API test engineer.
You will be given API documentation and a test request.
Your job is to generate a complete, executable Python test script.

Rules:
- Output ONLY raw Python code. No markdown, no backticks, no explanation.
- Use only the standard library and the `requests` library.
- The script must print PASSED or FAILED for each test case.
- Use http://localhost:8080 as the base URL unless the docs specify otherwise.
- Handle all edge cases mentioned in the documentation.
- Each test function must be independent.
"""

    docs_section = "=== RELEVANT API DOCUMENTATION ===\n\n"
    total_tokens = count_tokens(system_prompt) + count_tokens(query)
    included = 0

    for chunk in chunks:
        chunk_text = chunk["chunk_text"]
        chunk_tokens = count_tokens(chunk_text)

        if total_tokens + chunk_tokens > MAX_CONTEXT_TOKENS:
            break

        docs_section += f"--- {chunk['method']} {chunk['endpoint']} ---\n"
        docs_section += chunk_text + "\n\n"
        total_tokens += chunk_tokens
        included += 1

    final_prompt = (
        f"{system_prompt}\n\n"
        f"{docs_section}"
        f"=== TEST REQUEST ===\n{query}\n\n"
        f"=== GENERATE PYTHON TEST SCRIPT ==="
    )

    print(f"Prompt assembled: {included}/{len(chunks)} chunks, {total_tokens} tokens")
    return final_prompt