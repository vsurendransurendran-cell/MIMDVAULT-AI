import re
import httpx
from functools import lru_cache
from .config import settings

@lru_cache(maxsize=1)
def get_embedder():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(settings.embedding_model)

def embed_text(text: str):
    return get_embedder().encode(text, normalize_embeddings=True).tolist()

def split_text(text: str, size: int = 900, overlap: int = 120) -> list[str]:
    clean = re.sub(r"\s+", " ", text).strip()
    if not clean: return []
    chunks, start = [], 0
    while start < len(clean):
        end = min(len(clean), start + size)
        if end < len(clean):
            boundary = clean.rfind(" ", start, end)
            if boundary > start + size // 2: end = boundary
        chunks.append(clean[start:end].strip())
        if end == len(clean): break
        start = max(start + 1, end - overlap)
    return chunks

async def generate_answer(question: str, context: str) -> str:
    prompt = ("You are MINDVAULT AI, a careful knowledge assistant. Answer only from the supplied context. "
              "If the context does not contain the answer, say so clearly. Do not invent citations.\n\n"
              f"CONTEXT:\n{context[:14000]}\n\nQUESTION:\n{question}\n\nAnswer clearly and concisely.")
    async with httpx.AsyncClient(timeout=120) as client:
        try:
            response = await client.post(f"{settings.ollama_base_url.rstrip('/')}/api/generate",
                json={"model": settings.ollama_model, "prompt": prompt, "stream": False})
            response.raise_for_status()
            return response.json().get("response", "").strip() or "The model returned an empty answer."
        except httpx.HTTPError as exc:
            return f"AI model unavailable. Start Ollama and pull {settings.ollama_model}. Retrieved context is shown below for manual review. ({type(exc).__name__})"
