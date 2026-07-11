import json
import re

import httpx

from .config import get_settings
from .models import AIProviderConfig

_CHAPTER_PROMPT = """你是视频章节分析专家。根据以下字幕内容，按**语义转折**划分章节。

核心要求：
1. 按内容主题的切换来分段——当一个话题讲完、转入新话题时切分章节
2. 不要机械地按等长时间切，要根据内容真正的转折点
3. 每个章节标题**不超过 8 个汉字**，高度凝练（示例："开场与案例引入""铰接设置要点""多目标优化演示"）
4. 每行格式：MM:SS 标题
5. 第一个章节从 00:00 开始，覆盖整个视频
6. 章节数量根据内容转折自然决定，通常 8-16 个
7. 只输出章节列表，不要任何解释

视频总时长: {duration:.1f} 秒

字幕内容（已按时间均匀采样）:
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
