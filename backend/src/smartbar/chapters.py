import re

from .models import Chapter, ChapterOverview, SuspiciousSegment
from .ai import extract_chapters_text, extract_summary


def _parse_time(t: str) -> float:
    """解析 MM:SS 或 HH:MM:SS 为秒"""
    parts = t.strip().split(":")
    if len(parts) == 2:
        return int(parts[0]) * 60 + float(parts[1])
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    return 0.0


def summary_to_chapters(summary_data: dict, duration: float) -> ChapterOverview:
    """把 AI 纪要的 segments 转成 ChapterOverview"""
    segments = summary_data.get("segments", [])
    chapters = []
    for seg in segments:
        title = seg.get("title", "")[:15]
        start = _parse_time(seg.get("start", "0"))
        end = _parse_time(seg.get("end", "0"))
        if end <= start:
            end = start + 60
        chapters.append(Chapter(title=title, start_time=start, end_time=end, summary=seg.get("content", "")))
    if not chapters:
        return ChapterOverview(chapters=[], duration=duration)
    chapters.sort(key=lambda c: c.start_time)
    chapters[0].start_time = 0.0
    for i in range(len(chapters) - 1):
        chapters[i].end_time = chapters[i + 1].start_time
    chapters[-1].end_time = duration
    return ChapterOverview(chapters=chapters, duration=duration)


async def extract_summary_and_chapters(subtitles: list, duration: float) -> dict:
    """一步生成纪要 + 章节（基于纪要段落）"""
    sub_text = _sample_subtitles(subtitles, duration)
    summary_data = await extract_summary(sub_text, duration)
    overview = summary_to_chapters(summary_data, duration)
    # 构建完整纪要文档（概述 + 各段详析）供前端展示
    segments = summary_data.get("segments", [])
    doc_lines = [summary_data.get("summary", "")]
    for seg in segments:
        doc_lines.append(f"\n{seg.get('start', '')}-{seg.get('end', '')} {seg.get('title', '')}")
        doc_lines.append(seg.get("content", ""))
    full_doc = "\n".join(doc_lines)
    return {
        "summary": full_doc,
        "overview": overview.to_bilibili(),
        "chapters": [c.model_dump() for c in overview.chapters],
    }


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
    sub_text = _sample_subtitles(subtitles, duration)
    text = await extract_chapters_text(sub_text, duration)
    return ChapterOverview.from_text(text, duration)


def _sample_subtitles(subtitles: list, duration: float) -> str:
    """按时间窗口均匀采样字幕，确保 AI 看到整条视频全貌。

    窗口数约 24 个（每 5 分钟一窗），每窗取最有代表性的一句（最长），用时间戳标注。
    """
    if not subtitles:
        return ""
    # 每窗约 5 分钟，上限 24 窗
    num_windows = max(6, min(24, int(duration / 300) or 1))
    window_size = duration / num_windows
    lines = []
    for i in range(num_windows):
        ws = i * window_size
        in_window = [s for s in subtitles if ws <= s.start_time < ws + window_size]
        if not in_window:
            continue
        rep = max(in_window, key=lambda s: len(s.text))
        m, s_sec = divmod(int(rep.start_time), 60)
        lines.append(f"[{m:02d}:{s_sec:02d}] {rep.text}")
    return "\n".join(lines)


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
