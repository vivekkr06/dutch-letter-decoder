"""Thin wrapper around Nebius Token Factory (OpenAI-compatible)."""
import base64
import mimetypes
import time
from pathlib import Path

from openai import OpenAI

from . import config

_client = OpenAI(base_url=config.NEBIUS_BASE_URL, api_key=config.NEBIUS_API_KEY)


def _image_to_data_url(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    b64 = base64.b64encode(path.read_bytes()).decode()
    return f"data:{mime};base64,{b64}"


def chat(model: str, messages: list, **kwargs) -> dict:
    """Returns {'text', 'usage', 'latency_s'} so every call is measurable."""
    t0 = time.perf_counter()
    resp = _client.chat.completions.create(
        model=model,
        messages=messages,
        max_tokens=kwargs.pop("max_tokens", config.MAX_OUTPUT_TOKENS),
        temperature=kwargs.pop("temperature", 0),
        **kwargs,
    )
    return {
        "text": resp.choices[0].message.content,
        "finish_reason": resp.choices[0].finish_reason,
        "usage": resp.usage.model_dump() if resp.usage else {},
        "latency_s": round(time.perf_counter() - t0, 2),
    }


def vision(model: str, prompt: str, image_path: Path, **kwargs) -> dict:
    messages = [{
        "role": "user",
        "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": _image_to_data_url(image_path)}},
        ],
    }]
    return chat(model, messages, **kwargs)
