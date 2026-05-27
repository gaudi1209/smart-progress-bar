import re
from pathlib import Path

from .models import Subtitle


def parse_srt(content: str) -> list[Subtitle]:
    blocks = re.split(r"\n\s*\n", content.strip())
    subs = []
    for block in blocks:
        sub = _parse_srt_block(block)
        if sub:
            subs.append(sub)
    return subs


def parse_vtt(content: str) -> list[Subtitle]:
    text = re.sub(r"^WEBVTT.*\n", "", content.strip(), count=re.IGNORECASE)
    blocks = re.split(r"\n\s*\n", text)
    subs = []
    idx = 1
    for block in blocks:
        lines = block.strip().splitlines()
        timeline_idx = _find_timeline(lines, "-->")
        if timeline_idx < 0:
            continue
        start, end = _parse_webvtt_time(lines[timeline_idx])
        text_lines = lines[timeline_idx + 1 :]
        subs.append(Subtitle(index=idx, start_time=start, end_time=end, text=" ".join(text_lines).strip()))
        idx += 1
    return subs


def parse_ass(content: str) -> list[Subtitle]:
    subs = []
    idx = 1
    for line in content.splitlines():
        if not line.startswith("Dialogue:"):
            continue
        parts = line.split(",", 10)
        if len(parts) < 10:
            continue
        start = _parse_ass_time(parts[1].strip())
        end = _parse_ass_time(parts[2].strip())
        text = parts[9].replace("\\N", " ").replace("\\n", " ").replace("{\\*}", "").strip()
        text = re.sub(r"\{[^}]*\}", "", text)
        if text:
            subs.append(Subtitle(index=idx, start_time=start, end_time=end, text=text))
            idx += 1
    return subs


def parse_file(path: Path) -> list[Subtitle]:
    content = _read_with_encoding(path)
    suffix = path.suffix.lower()
    if suffix == ".srt":
        return parse_srt(content)
    if suffix == ".vtt":
        return parse_vtt(content)
    if suffix in (".ass", ".ssa"):
        return parse_ass(content)
    return []


def estimate_duration(subtitles: list[Subtitle]) -> float:
    if not subtitles:
        return 0.0
    return subtitles[-1].end_time


def _read_with_encoding(path: Path) -> str:
    raw = path.read_bytes()
    for enc in ("utf-8", "utf-8-sig", "gbk", "gb2312", "latin-1"):
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("latin-1")


def _parse_srt_block(block: str) -> Subtitle | None:
    lines = block.strip().splitlines()
    if len(lines) < 2:
        return None
    timeline_idx = _find_timeline(lines, "-->")
    if timeline_idx < 0:
        return None
    start, end = _parse_srt_time(lines[timeline_idx])
    text_lines = lines[timeline_idx + 1 :]
    idx = int(lines[0].strip()) if timeline_idx > 0 else 1
    return Subtitle(index=idx, start_time=start, end_time=end, text=" ".join(text_lines).strip())


_SRT_TS = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)")
_WEBVTT_TS = re.compile(r"(\d+):(\d+)(?::(\d+))?[.](\d+)")


def _parse_srt_time(line: str) -> tuple[float, float]:
    parts = line.split("-->")
    return _convert_ts(parts[0].strip()), _convert_ts(parts[1].strip())


def _convert_ts(ts: str) -> float:
    m = _SRT_TS.match(ts)
    if not m:
        return 0.0
    h, mi, s, ms = int(m[1]), int(m[2]), int(m[3]), int(m[4].ljust(3, "0")[:3])
    return h * 3600 + mi * 60 + s + ms / 1000


def _parse_webvtt_time(line: str) -> tuple[float, float]:
    parts = line.split("-->")
    return _convert_vtt_ts(parts[0].strip()), _convert_vtt_ts(parts[1].strip())


def _convert_vtt_ts(ts: str) -> float:
    m = _WEBVTT_TS.match(ts)
    if not m:
        return 0.0
    h = int(m[1])
    mi = int(m[2])
    s = int(m[3] or 0)
    ms = int((m[4] or "0").ljust(3, "0")[:3])
    return h * 3600 + mi * 60 + s + ms / 1000


def _parse_ass_time(ts: str) -> float:
    parts = ts.split(":")
    if len(parts) != 3:
        return 0.0
    return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])


def _find_timeline(lines: list[str], separator: str) -> int:
    for i, line in enumerate(lines):
        if separator in line:
            return i
    return -1
