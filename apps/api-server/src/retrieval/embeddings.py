"""Turn text into vectors, so that similar texts end up close together."""

import hashlib
import math
import re
from collections import Counter
from typing import Protocol

import httpx

_WORD = re.compile(r"[^\W\d]\w+")
_COMMON = frozenset(
    "a an and are as at be by for from has in is it no not of on or the to was with".split()
)


class EmbeddingError(Exception):
    """The service gave no usable vectors."""


class Embedder(Protocol):
    name: str
    # Below this, two texts are not worth calling similar. It differs between models.
    min_similarity: float

    async def embed(self, texts: list[str]) -> list[list[float]]: ...


class WordEmbedder:
    """Works offline by counting words. It finds shared words, not shared meaning."""

    name = "words"
    min_similarity = 0.3
    size = 1024

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    def _vector(self, text: str) -> list[float]:
        vector = [0.0] * self.size
        words = Counter(word for word in _WORD.findall(text.lower()) if word not in _COMMON)
        for word, count in words.items():
            # Python's own hash() changes with every start.
            position = int.from_bytes(hashlib.sha256(word.encode()).digest()[:4]) % self.size
            vector[position] += 1 + math.log(count)
        if not words:
            # A vector of zeros has no direction and cannot be compared.
            vector[0] = 1.0
        return vector


class ApiEmbedder:
    """Any service with an OpenAI-compatible embeddings API, for example Ollama."""

    def __init__(self, http: httpx.AsyncClient, *, model: str, min_similarity: float) -> None:
        self._http = http
        self.name = model
        self.min_similarity = min_similarity

    async def embed(self, texts: list[str]) -> list[list[float]]:
        try:
            response = await self._http.post(
                "embeddings", json={"model": self.name, "input": texts}
            )
        except httpx.HTTPError as exc:
            raise EmbeddingError(f"could not be reached ({type(exc).__name__})") from exc
        if not response.is_success:
            raise EmbeddingError(f"answered with status {response.status_code}")
        try:
            items = sorted(response.json()["data"], key=lambda item: item["index"])
            vectors = [[float(number) for number in item["embedding"]] for item in items]
        except (ValueError, KeyError, TypeError) as exc:
            raise EmbeddingError("sent an unexpected response") from exc
        if len(vectors) != len(texts) or not all(vectors):
            raise EmbeddingError("did not send one vector for each text")
        return vectors
