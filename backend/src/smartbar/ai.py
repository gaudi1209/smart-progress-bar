import json
import re

import httpx

from .config import get_settings
from .models import AIProviderConfig

_CHAPTER_PROMPT = """你是视频章节分析专家。根据以下字幕内容，将视频划分为 5-15 个章节。

要求：
1. 每个章节用一行输出：MM:SS 章节标题
2. 标题简洁有意义，不超过 15 字
3. 时间必须从 00:00 开始，覆盖整个视频
4. 只输出章节列表，不要其他内容

视频总时长: {duration:.1f} 秒

字幕内容:
{subtitles}"""


async def chat(prompt: str, *, provider: str = "default") -> str:
    config = _get_provider(provider)
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            f"{config.api_base}/v1/chat/completions",
            headers={"Authorization": f"Bearer {config.api_key}"},
            json={
                "model": config.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.3,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]


async def chat_json(prompt: str, *, provider: str = "default") -> dict:
    text = await chat(prompt, provider=provider)
    return _extract_json(text)


async def extract_chapters_text(subtitles_text: str, duration: float) -> str:
    prompt = _CHAPTER_PROMPT.format(duration=duration, subtitles=subtitles_text[:15000])
    return await chat(prompt)


def _extract_json(text: str) -> dict:
    m = re.search(r"```(?:json)?\s*(\{.*?\}|\[.*?\])\s*```", text, re.DOTALL)
    if m:
        return json.loads(m.group(1))
    m = re.search(r"(\{.*?\}|\[.*?\])", text, re.DOTALL)
    if m:
        return json.loads(m.group(1))
    return {}


def _get_provider(provider: str) -> AIProviderConfig:
    settings = get_settings()
    if provider == "ollama":
        return settings.ollama
    return settings.ai
