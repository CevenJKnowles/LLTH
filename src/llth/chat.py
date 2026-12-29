"""Sends messages to llama-server and yields the reply as it arrives."""

import json
from collections.abc import AsyncIterator

import httpx

from llth.experts import Expert
from llth.servers import ServerSettings
from llth.thinking import Splitter

USAGE_KEYS = ("prompt_tokens", "completion_tokens")


async def count_tokens(settings: ServerSettings, text: str) -> int | None:
    """The length of text in the running model's tokens; None if it cannot say."""
    url = f"http://127.0.0.1:{settings.port}/tokenize"
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(url, json={"content": text})
            response.raise_for_status()
            return len(response.json()["tokens"])
    except (httpx.HTTPError, ValueError, KeyError):
        return None


async def stream_reply(
    settings: ServerSettings, expert: Expert, messages: list[dict]
) -> AsyncIterator[dict]:
    """Yield {"text": ...} for each piece of the reply, then {"usage": ...}.

    A failure of the model server ends the stream with one {"error": ...} event.
    """
    url = f"http://127.0.0.1:{settings.port}/v1/chat/completions"
    body = {
        "messages": messages,
        "stream": True,
        "stream_options": {"include_usage": True},
        "max_tokens": expert.max_tokens,
        "reasoning_effort": expert.effort,
    }
    splitter = Splitter()
    try:
        async with (
            httpx.AsyncClient(timeout=None) as client,
            client.stream("POST", url, json=body) as response,
        ):
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.startswith("data: ") or line == "data: [DONE]":
                    continue
                chunk = json.loads(line.removeprefix("data: "))
                if chunk["choices"]:
                    delta = chunk["choices"][0]["delta"]
                    if text := delta.get("content"):
                        yield {"text": text}
                    if reasoning := delta.get("reasoning_content"):
                        for event in splitter.feed(reasoning):
                            yield event
                    if finish := chunk["choices"][0].get("finish_reason"):
                        for event in splitter.finish():
                            yield event
                        yield {"finish": finish}
                if "usage" in chunk:
                    timings = chunk.get("timings", {})
                    usage = {key: chunk["usage"][key] for key in USAGE_KEYS}
                    usage["tokens_per_second"] = timings.get("predicted_per_second")
                    yield {"usage": usage}
    except httpx.HTTPStatusError as error:
        yield {"error": f"The model server answered {error.response.status_code}."}
    except httpx.HTTPError:
        yield {"error": "The model server stopped answering."}
