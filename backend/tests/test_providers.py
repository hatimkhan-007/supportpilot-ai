import json

import httpx
import pytest

from app.core.exceptions import ProviderError
from app.rag.embeddings import OpenAICompatibleEmbeddings
from app.rag.llm import OpenAICompatibleLLM


def embeddings(handler, **kw):
    return OpenAICompatibleEmbeddings(
        base_url="https://ai.example/v1/", api_key="sk-test", model="embed-1",
        backoff_seconds=0, client=httpx.Client(transport=httpx.MockTransport(handler)), **kw,
    )


def llm(handler, **kw):
    return OpenAICompatibleLLM(
        base_url="https://ai.example/v1", api_key="sk-test", model="chat-1",
        backoff_seconds=0, client=httpx.Client(transport=httpx.MockTransport(handler)), **kw,
    )


def embedding_response(vectors, shuffle=False):
    data = [{"index": i, "embedding": v} for i, v in enumerate(vectors)]
    return httpx.Response(200, json={"data": list(reversed(data)) if shuffle else data})


# ------------------------------------------------------------------- embeddings


def test_embeddings_request_shape_and_ordering():
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["authorization"]
        seen["body"] = json.loads(request.content)
        return embedding_response([[1.0, 0.0], [0.0, 1.0]], shuffle=True)

    assert embeddings(handler).embed(["a", "b"]) == [[1.0, 0.0], [0.0, 1.0]]
    assert seen["url"] == "https://ai.example/v1/embeddings"
    assert seen["auth"] == "Bearer sk-test"
    assert seen["body"] == {"model": "embed-1", "input": ["a", "b"]}


def test_embeddings_are_batched():
    sizes = []

    def handler(request):
        batch = json.loads(request.content)["input"]
        sizes.append(len(batch))
        return embedding_response([[0.1]] * len(batch))

    result = embeddings(handler, batch_size=2).embed(list("abcde"))
    assert len(result) == 5 and sizes == [2, 2, 1]


def test_embed_query_returns_single_vector():
    assert embeddings(lambda r: embedding_response([[0.5, 0.5]])).embed_query("q") == [0.5, 0.5]


def test_transient_errors_are_retried_then_succeed():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(503) if calls["n"] < 3 else embedding_response([[1.0]])

    assert embeddings(handler, max_retries=2).embed(["a"]) == [[1.0]]
    assert calls["n"] == 3


def test_retries_are_bounded():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(500)

    with pytest.raises(ProviderError, match="HTTP 500"):
        embeddings(handler, max_retries=2).embed(["a"])
    assert calls["n"] == 3


def test_timeouts_and_connection_errors_are_retried_and_reported():
    def handler(request):
        raise httpx.ConnectTimeout("slow")

    with pytest.raises(ProviderError, match="timed out"):
        embeddings(handler, max_retries=1).embed(["a"])

    def refuse(request):
        raise httpx.ConnectError("refused")

    with pytest.raises(ProviderError, match="could not be reached"):
        embeddings(refuse, max_retries=0).embed(["a"])


def test_auth_failure_is_not_retried_and_never_leaks_the_body():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(401, text="bad key; your prompt was: TOP SECRET CUSTOMER DATA")

    with pytest.raises(ProviderError) as info:
        embeddings(handler, max_retries=3).embed(["a"])
    assert calls["n"] == 1
    assert "credentials" in info.value.detail
    assert "SECRET" not in info.value.detail and "sk-test" not in info.value.detail


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, text="not json"),
        httpx.Response(200, json={"nope": []}),
        httpx.Response(200, json={"data": [{"index": 0, "embedding": []}]}),
        httpx.Response(200, json={"data": [{"index": 0, "embedding": [1.0]}]}),  # 1 of 2
    ],
)
def test_malformed_embedding_responses_are_rejected(response):
    with pytest.raises(ProviderError):
        embeddings(lambda r: response).embed(["a", "b"])


# --------------------------------------------------------------------------- LLM


def chat_response(text):
    return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": text}}]})


def test_complete_sends_messages_and_returns_trimmed_text():
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        return chat_response("  Hello there  ")

    messages = [{"role": "system", "content": "s"}, {"role": "user", "content": "hi"}]
    assert llm(handler).complete(messages, temperature=0.3, max_tokens=50) == "Hello there"
    assert seen["url"] == "https://ai.example/v1/chat/completions"
    assert seen["body"] == {
        "model": "chat-1", "messages": messages, "temperature": 0.3, "stream": False, "max_tokens": 50,
    }


@pytest.mark.parametrize(
    "response",
    [chat_response("   "), httpx.Response(200, json={"choices": []}), httpx.Response(200, text="oops")],
)
def test_complete_rejects_empty_or_malformed_responses(response):
    with pytest.raises(ProviderError):
        llm(lambda r: response).complete([{"role": "user", "content": "hi"}])


def sse(*events):
    body = "".join(f"data: {e}\n\n" for e in events)
    return httpx.Response(200, content=body.encode(), headers={"content-type": "text/event-stream"})


def delta(text):
    return json.dumps({"choices": [{"delta": {"content": text}}]})


def test_stream_yields_fragments_in_order():
    response = sse(
        json.dumps({"choices": [{"delta": {"role": "assistant"}}]}), delta("Hel"), delta("lo"), "[DONE]"
    )
    assert "".join(llm(lambda r: response).stream([{"role": "user", "content": "hi"}])) == "Hello"


def test_stream_sets_stream_flag():
    seen = {}

    def handler(request):
        seen["stream"] = json.loads(request.content)["stream"]
        return sse(delta("x"), "[DONE]")

    list(llm(handler).stream([{"role": "user", "content": "hi"}]))
    assert seen["stream"] is True


def test_stream_http_error_and_empty_and_malformed():
    with pytest.raises(ProviderError, match="credentials"):
        list(llm(lambda r: httpx.Response(401, text="nope")).stream([]))
    with pytest.raises(ProviderError, match="empty"):
        list(llm(lambda r: sse("[DONE]")).stream([]))
    with pytest.raises(ProviderError, match="malformed"):
        list(llm(lambda r: sse("{not json")).stream([]))
