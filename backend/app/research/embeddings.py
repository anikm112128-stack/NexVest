import os

import httpx

from ..config import VECTOR_SEARCH_ENABLED


async def embed_texts(texts: list[str]) -> tuple[str, list[list[float]]] | None:
    """OpenAI embedding adapter; keys and calls remain on the backend."""
    key = os.getenv("OPENAI_API_KEY", "")
    if not key or not VECTOR_SEARCH_ENABLED:
        return None
    model = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
    async with httpx.AsyncClient(timeout=httpx.Timeout(25.0, connect=10.0)) as client:
        response = await client.post("https://api.openai.com/v1/embeddings", headers={"Authorization": f"Bearer {key}"}, json={"model": model, "input": texts, "dimensions": 1536})
        response.raise_for_status()
        items = sorted(response.json()["data"], key=lambda item: item["index"])
        return model, [item["embedding"] for item in items]
