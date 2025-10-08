import os
import hashlib
from typing import List
import requests


def _fallback_embedding(text: str, dim: int = 1536) -> List[float]:
    """Deterministic fallback embedding (not semantic) useful for local testing."""
    # Use SHA256 digest to generate deterministic bytes, expand to required dim
    h = hashlib.sha256(text.encode("utf-8")).digest()
    out = []
    i = 0
    while len(out) < dim:
        # take 4 bytes at a time to form a 32-bit int
        chunk = h[i % len(h)]
        # generate pseudo-random float from byte
        out.append(((chunk & 0xFF) / 255.0) * 2 - 1)
        i += 1
    return out[:dim]


def _try_gemini_embedding(text: str) -> List[float] | None:
    """
    Try to call a Gemini / Google embeddings endpoint.
    Configure GEMINI_EMBEDDINGS_URL and GEMINI_API_KEY in .env.
    Example GEMINI_EMBEDDINGS_URL (adjust for your provider):
      https://generativelanguage.googleapis.com/v1beta2/models/textembedding-gecko-001:embedText
    """
    url = os.getenv("GEMINI_EMBEDDINGS_URL")
    key = os.getenv("GEMINI_API_KEY")
    if not url or not key:
        return None

    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    # Many providers expect {"input": "..."} or {"instances": [{"content": "..."}]}.
    # Try a couple of common payload shapes.
    payloads = [
        {"input": text},
        {"instances": [{"content": text}]},
        {"instances": [text]},
    ]

    for payload in payloads:
        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=15)
            if resp.status_code != 200:
                continue
            j = resp.json()
            # Try common response shapes:
            # 1) {"embedding": [...]}
            if isinstance(j.get("embedding"), list):
                return [float(v) for v in j["embedding"]]
            # 2) {"data":[{"embedding": [...]}]} or {"predictions":[{"embedding": [...]}]}
            if isinstance(j.get("data"), list) and isinstance(j["data"][0].get("embedding"), list):
                return [float(v) for v in j["data"][0]["embedding"]]
            if isinstance(j.get("predictions"), list) and isinstance(j["predictions"][0].get("embedding"), list):
                return [float(v) for v in j["predictions"][0]["embedding"]]
            # 3) some Google endpoints return {"embedding": {"value": [...]}} or nested fields
            # Try to find any list of floats in the JSON (best-effort)
            def find_first_list(obj):
                if isinstance(obj, list):
                    if all(isinstance(x, (int, float)) for x in obj):
                        return obj
                    for item in obj:
                        res = find_first_list(item)
                        if res:
                            return res
                elif isinstance(obj, dict):
                    for v in obj.values():
                        res = find_first_list(v)
                        if res:
                            return res
                return None
            found = find_first_list(j)
            if found:
                return [float(v) for v in found]
        except Exception:
            continue
    return None


def get_embedding(text: str) -> List[float]:
    """Return embedding vector for text.

    Order of attempts:
      1) OpenAI (if OPENAI_API_KEY + openai lib)
      2) Gemini/Google via GEMINI_API_KEY + GEMINI_EMBEDDINGS_URL (requests)
      3) Deterministic fallback (for local testing)
    """
    try:
        import openai
    except Exception:
        openai = None

    api_key = os.getenv("OPENAI_API_KEY")
    if openai and api_key:
        try:
            openai.api_key = api_key
            for model in ("text-embedding-3-small", "text-embedding-3-large", "text-embedding-ada-002"):
                try:
                    resp = openai.Embedding.create(model=model, input=text)
                    emb = resp["data"][0]["embedding"]
                    return [float(v) for v in emb]
                except Exception:
                    continue
        except Exception:
            pass

    # Try Gemini / Google style embeddings next
    gem_emb = _try_gemini_embedding(text)
    if gem_emb:
        return gem_emb

    # fallback deterministic embedding
    return _fallback_embedding(text)
