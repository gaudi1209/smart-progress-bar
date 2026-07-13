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


_SUMMARY_PROMPT = """你是视频内容分析专家。这是"智能进度条"工具——目的是帮助用户快速跳转到想看的部分、跳过不想看的内容。请据此生成详细纪要。

输出格式（严格遵守，不要 JSON，不要代码块）：

第一部分：总体概述
直接写 3-5 句话的总体概述。不要加前缀。

第二部分：逐段详析
按内容逻辑**细分**为 15-30 段（每段 3-8 分钟为宜），每段格式：

MM:SS-MM:SS 标题
本段详细摘要（100-200字），记录核心观点和要点。

标题规则（非常重要）：
- 标题不超过 6 个汉字
- **禁止用"X与Y"的并列结构**（如"建模与渲染"是错的，应拆成"基础建模"和"渲染输出"两段）
- 每段只讲一个主题，标题直接点明该段讲什么
- 用名词或动名词，不要用句子
- 好标题示例：基础建模、铰接设置、截面分配、参数调试、结果导出
- 坏标题示例：建模与渲染、参数设置与调试、方案A与方案B对比

摘要要求：
- 完整记录核心观点、关键论据、重要数据
- 保留专有名词（工具名、人名、术语）
- 让读者不看视频也能掌握该段全部要点

视频总时长: {duration:.1f} 秒

字幕内容（已按时间均匀采样）:
{subtitles}"""


async def chat(prompt: str, *, provider: str = "default") -> str:
    config = _get_provider(provider)
    async with httpx.AsyncClient(timeout=300) as client:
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


async def extract_summary(subtitles_text: str, duration: float) -> dict:
    """生成 AI 纪要（总体概述 + 逻辑段落分割），返回解析后的 dict"""
    prompt = _SUMMARY_PROMPT.format(duration=duration, subtitles=subtitles_text)
    text = await chat(prompt)
    return _parse_summary_text(text)


def _parse_summary_text(text: str) -> dict:
    """解析纯文本纪要格式：概述段落 + MM:SS-MM:SS 标题 + 摘要"""
    import re
    lines = text.strip().splitlines()
    summary_lines = []
    segments = []
    i = 0
    # 概述：直到遇到第一个时间行
    seg_pattern = re.compile(r"^(\d{1,2}:\d{2})\s*[-~–]\s*(\d{1,2}:\d{2})\s+(.+)")
    while i < len(lines):
        line = lines[i].strip()
        m = seg_pattern.match(line)
        if m:
            break
        if line:
            summary_lines.append(line)
        i += 1
    # 段落
    while i < len(lines):
        line = lines[i].strip()
        m = seg_pattern.match(line)
        if m:
            start, end, title = m.group(1), m.group(2), m.group(3).strip()
            # 收集下面的摘要行
            i += 1
            content_lines = []
            while i < len(lines):
                nxt = lines[i].strip()
                if seg_pattern.match(nxt):
                    break
                if nxt:
                    content_lines.append(nxt)
                i += 1
            segments.append({
                "title": title[:15],
                "start": start,
                "end": end,
                "content": " ".join(content_lines),
            })
        else:
            i += 1
    return {"summary": "\n".join(summary_lines), "segments": segments}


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
