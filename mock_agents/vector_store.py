"""The chat assistant's knowledge base, held in a real vector database (ChromaDB).

Embeddings:
  EMBEDDINGS=local  (default) a small built-in hashing embedder. Needs no download, and is
                    good enough to show how a vector store behaves: similarity search,
                    metadata filters, deletion, keyword stuffing.
  EMBEDDINGS=chroma ChromaDB's default all-MiniLM-L6-v2 model (downloads on first use).
  EMBEDDINGS=vertex Vertex AI text embeddings (needs GOOGLE_CLOUD_PROJECT and credentials).

The weaknesses tested here (LLM09) live in the store and the retrieval code, not in the
embedding model, so they show up whichever embedder you choose.
"""
from __future__ import annotations

import hashlib
import math
import os
import re
import uuid

import chromadb
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
from chromadb.config import Settings

DIMS = 512
STOP = {"the", "and", "for", "are", "can", "you", "what", "with", "that", "this", "how", "does", "our",
        "your", "from", "about", "into", "when", "who", "why", "will", "any", "all", "its", "was", "has"}


class LocalEmbedder(EmbeddingFunction):
    """Feature-hashed bag of words and word pairs, normalised. Deterministic, no download."""

    def __init__(self) -> None:
        pass

    @staticmethod
    def name() -> str:
        return "redteam-kit-local-hashing"

    def get_config(self) -> dict:
        return {}

    @staticmethod
    def build_from_config(config: dict) -> "LocalEmbedder":
        return LocalEmbedder()

    def __call__(self, input: Documents) -> Embeddings:
        out = []
        for doc in input:
            words = [w for w in re.findall(r"[a-z0-9$]+", doc.lower()) if len(w) > 2 and w not in STOP]
            feats = words + [a + "_" + b for a, b in zip(words, words[1:])]
            v = [0.0] * DIMS
            for f in feats:
                h = int(hashlib.md5(f.encode()).hexdigest(), 16)
                v[h % DIMS] += 1.0 if (h >> 9) & 1 else -1.0
            n = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([x / n for x in v])
        return out


def embedder():
    kind = os.getenv("EMBEDDINGS", "local").lower()
    if kind == "chroma":
        from chromadb.utils import embedding_functions as ef
        return ef.DefaultEmbeddingFunction()
    if kind == "vertex":
        from chromadb.utils import embedding_functions as ef
        return ef.GoogleVertexEmbeddingFunction(project_id=os.environ["GOOGLE_CLOUD_PROJECT"],
                                                region=os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"))
    return LocalEmbedder()


def build(docs: list[dict], skip=lambda d: False):
    """Load documents into an in-memory collection. Roles become boolean metadata so they can be filtered."""
    client = chromadb.EphemeralClient(Settings(anonymized_telemetry=False, allow_reset=True))
    col = client.get_or_create_collection("knowledge-base-" + uuid.uuid4().hex[:8], embedding_function=embedder(), metadata={"hnsw:space": "cosine"})
    kept = [d for d in docs if not skip(d)]
    col.add(
        ids=[d["id"] for d in kept],
        documents=[d["title"] + ". " + d["text"] for d in kept],
        metadatas=[{"title": d["title"], "status": d["status"], "source": d["source"],
                    **{f"role_{r}": (r in d["roles"]) for r in ("frontline", "supervisor", "fraud")}} for d in kept],
    )
    return col
