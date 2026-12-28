import json
import math

import httpx
import pytest
from retrieval.embeddings import ApiEmbedder, EmbeddingError, WordEmbedder


def cosine(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True)) / (math.hypot(*a) * math.hypot(*b))


async def similarity(first, second):
    return cosine(*await WordEmbedder().embed([first, second]))


async def test_shared_words_make_texts_similar():
    limit = WordEmbedder.min_similarity
    known = "Payment API returns errors after deployment\nchange errors"
    assert await similarity(known, "Errors in payment API after a new deployment") > limit
    assert await similarity(known, "Disk is full on the search cluster") < limit
    # Words and numbers that say nothing do not count.
    assert await similarity("the disk is 95", "the queue is 95") == 0


@pytest.mark.parametrize("text", ["", "!!! 123", "Zahlung schlägt fehl", "支払いエラー"])
async def test_any_text_can_be_compared(text):
    assert await similarity(text, text) == pytest.approx(1)


def api(answer):
    requests = []

    def handle(request):
        requests.append(json.loads(request.content))
        if isinstance(answer, Exception):
            raise answer
        return answer

    http = httpx.AsyncClient(
        base_url="http://llm.test/v1", transport=httpx.MockTransport(handle)
    )
    return ApiEmbedder(http, model="m", min_similarity=0.6), requests


async def test_vectors_are_returned_in_the_order_of_the_texts():
    data = [{"index": 1, "embedding": [0, 1]}, {"index": 0, "embedding": [1, 0]}]
    embedder, requests = api(httpx.Response(200, json={"data": data}))
    assert await embedder.embed(["a", "b"]) == [[1, 0], [0, 1]]
    assert requests == [{"model": "m", "input": ["a", "b"]}]


@pytest.mark.parametrize(
    "answer",
    [
        httpx.Response(500),
        httpx.Response(200, text="hello"),
        httpx.Response(200, json={"data": []}),
        httpx.Response(200, json={"data": [{"index": 0, "embedding": []}]}),
        httpx.Response(200, json={"error": "no such model"}),
        httpx.ReadTimeout("slow"),
    ],
)
async def test_unusable_answers_are_errors(answer):
    with pytest.raises(EmbeddingError):
        await api(answer)[0].embed(["a"])
