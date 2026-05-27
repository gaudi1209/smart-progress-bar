import re

from .models import Chapter, ChapterOverview, SuspiciousSegment
from .ai import extract_chapters_text


def extract_auto(subtitles: list, duration: float, interval: int = 60) -> ChapterOverview:
    interval = max(30, min(300, interval))
    chapters = []
    start = 0.0
    num = 1
    while start < duration:
        end = min(start + interval, duration)
        title = _extract_title(subtitles, start, end) or f"章节 {num}"
        chapters.append(Chapter(title=title, start_time=start, end_time=end))
        start = end
        num += 1
    return ChapterOverview(chapters=chapters, duration=duration)


async def extract_ai(subtitles: list, duration: float) -> ChapterOverview:
    sub_text = "\n".join(f"[{s.start_time:.1f}s] {s.text}" for s in subtitles)
    if len(sub_text) > 15000:
        sub_text = sub_text[:15000] + "\n...(已截断)"
    text = await extract_chapters_text(sub_text, duration)
    return ChapterOverview.from_text(text, duration)


def validate(chapters: list[Chapter], duration: float) -> dict:
    issues = []
    if not chapters:
        return {"valid": False, "issues": [{"code": "EMPTY", "message": "章节列表为空"}], "chapters": []}
    fixed = sorted([c.model_copy() for c in chapters], key=lambda c: c.start_time)
    for i, ch in enumerate(fixed):
        if ch.end_time < ch.start_time:
            issues.append({"code": "TIME_ORDER", "message": f"章节 {i+1} 结束时间早于开始时间"})
        if ch.start_time > duration:
            issues.append({"code": "EXCEED", "message": f"章节 {i+1} 超出视频时长"})
    for i in range(len(fixed) - 1):
        if fixed[i].end_time > fixed[i + 1].start_time:
            issues.append({"code": "OVERLAP", "message": f"章节 {i+1} 与 {i+2} 重叠"})
    blocking = [i for i in issues if i["code"] in ("TIME_ORDER", "EXCEED", "OVERLAP")]
    if blocking:
        return {"valid": False, "issues": blocking, "chapters": [c.model_dump() for c in fixed]}
    fixed = _fix_gaps(fixed, duration)
    return {"valid": True, "issues": issues, "chapters": [c.model_dump() for c in fixed]}


def detect_suspicious(subtitles: list, duration: float) -> list[SuspiciousSegment]:
    segments = []
    silences = _find_silence_gaps(subtitles)
    for s in silences:
        segments.append(SuspiciousSegment(type="silence", start_time=s[0], end_time=s[1], suggestion="长时间无语音"))
    return segments


def format_ffmetadata(chapters: list[Chapter], duration: float) -> str:
    lines = [";FFMETADATA1"]
    for ch in chapters:
        start_ms = int(ch.start_time * 1000)
        end_ms = int(ch.end_time * 1000)
        lines.append(f"[CHAPTER]\nTIMEBASE=1/1000\nSTART={start_ms}\nEND={end_ms}\ntitle={ch.title}\n")
    return "\n".join(lines)


def _extract_title(subs: list, start: float, end: float) -> str:
    segment = [s for s in subs if start <= s.start_time < end]
    if not segment:
        return ""
    text = segment[0].text.strip()
    text = re.sub(r"[\s，。！？、；：""''…—]+", " ", text).strip()
    return text[:15] + "..." if len(text) > 15 else text


def _fix_gaps(chapters: list[Chapter], duration: float) -> list[Chapter]:
    if not chapters:
        return chapters
    result = []
    for i, ch in enumerate(chapters):
        start, end = ch.start_time, ch.end_time
        if i == 0 and start > 0:
            start = 0
        if i > 0 and result[-1].end_time < start:
            result[-1] = Chapter(title=result[-1].title, start_time=result[-1].start_time, end_time=start)
        if i == len(chapters) - 1 and end < duration:
            end = duration
        end = min(end, duration)
        result.append(Chapter(title=ch.title, start_time=start, end_time=end, summary=ch.summary, action=ch.action))
    return result


def _find_silence_gaps(subs: list, threshold: float = 5.0) -> list[tuple[float, float]]:
    gaps = []
    for i in range(len(subs) - 1):
        gap = subs[i + 1].start_time - subs[i].end_time
        if gap >= threshold:
            gaps.append((subs[i].end_time, subs[i + 1].start_time))
    return gaps
