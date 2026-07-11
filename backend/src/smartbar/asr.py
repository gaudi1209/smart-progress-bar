import subprocess
import tempfile
from pathlib import Path

import httpx

from .models import Subtitle

# 目标分块间隔（秒）—— 漂移被限制在单块内
TARGET_CHUNK = 300
# 静音检测阈值
SILENCE_DB = -40
SILENCE_MIN = 0.5


def extract_audio(video_path: str | Path, output_path: str | Path) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-i", str(video_path),
        "-vn", "-acodec", "pcm_s16le",
        "-ar", "16000", "-ac", "1",
        "-y", str(output_path),
    ]
    subprocess.run(cmd, capture_output=True, check=True)
    return output_path


def _probe_duration(path: Path) -> float:
    cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration",
           "-of", "default=noprint_wrappers=1:nokey=1", str(path)]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return float(result.stdout.strip())


def _detect_silences(audio_path: Path) -> list[tuple[float, float]]:
    """检测所有静音段 [(start, end), ...]"""
    cmd = [
        "ffmpeg", "-i", str(audio_path),
        "-af", f"silencedetect=noise={SILENCE_DB}dB:d={SILENCE_MIN}",
        "-f", "null", "-",
    ]
    result = subprocess.run(cmd, capture_output=True, check=False)
    stderr_text = (result.stderr or b"").decode("utf-8", errors="replace")
    starts: list[float] = []
    ends: list[float] = []
    for line in stderr_text.splitlines():
        if "silence_start:" in line:
            v = line.split("silence_start:")[1].strip().split()[0]
            starts.append(float(v))
        elif "silence_end:" in line:
            v = line.split("silence_end:")[1].strip().split()[0]
            ends.append(float(v))
    return list(zip(starts, ends))


def _plan_cut_points(duration: float, silences: list[tuple[float, float]]) -> list[float]:
    """在静音中点规划切分点，返回每块的起始秒列表（含 0.0）"""
    cuts = [0.0]
    for target in range(TARGET_CHUNK, int(duration), TARGET_CHUNK):
        # 在 [target-60, target+60] 范围内找最近的静音中点
        candidates = [
            (s + e) / 2 for s, e in silences
            if target - 60 <= (s + e) / 2 <= target + 60
        ]
        if candidates:
            # 选离 target 最近的
            cuts.append(min(candidates, key=lambda c: abs(c - target)))
        else:
            # 没有静音点，硬切
            cuts.append(float(target))
    return cuts


def _split_chunks(audio_path: Path, out_dir: Path) -> list[tuple[float, Path]]:
    """按静音点切分音频，返回 [(起始秒, 块路径), ...]"""
    duration = _probe_duration(audio_path)
    silences = _detect_silences(audio_path)
    cuts = _plan_cut_points(duration, silences)

    chunks = []
    for idx, start in enumerate(cuts):
        end = cuts[idx + 1] if idx + 1 < len(cuts) else duration
        chunk_path = out_dir / f"chunk_{idx:04d}.wav"
        cmd = [
            "ffmpeg", "-y",
            "-ss", str(start), "-to", str(end),
            "-i", str(audio_path),
            "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1",
            str(chunk_path),
        ]
        subprocess.run(cmd, capture_output=True, check=True)
        chunks.append((start, chunk_path))
    return chunks


async def transcribe(audio_path: str | Path, *, server_url: str = "http://localhost:10095") -> list[Subtitle]:
    audio_path = Path(audio_path)
    duration = _probe_duration(audio_path)

    if duration <= TARGET_CHUNK:
        return await _transcribe_whole(audio_path, server_url)

    out_dir = audio_path.parent / "_chunks"
    out_dir.mkdir(exist_ok=True)
    chunks = _split_chunks(audio_path, out_dir)

    all_subs: list[Subtitle] = []
    async with httpx.AsyncClient(timeout=600) as client:
        for chunk_start, chunk_path in chunks:
            with open(chunk_path, "rb") as f:
                resp = await client.post(
                    f"{server_url}/v1/audio/transcriptions",
                    files={"file": f},
                    data={"model": "paraformer-zh", "language": "zh"},
                )
            resp.raise_for_status()
            data = resp.json()
            segments = data.get("segments", [])
            for s in segments:
                all_subs.append(Subtitle(
                    index=len(all_subs) + 1,
                    start_time=s.get("start", 0) + chunk_start,
                    end_time=s.get("end", 0) + chunk_start,
                    text=s.get("text", ""),
                ))
            chunk_path.unlink(missing_ok=True)

    try:
        out_dir.rmdir()
    except OSError:
        pass

    return all_subs if all_subs else [Subtitle(index=1, start_time=0, end_time=0, text="")]


async def _transcribe_whole(audio_path: Path, server_url: str) -> list[Subtitle]:
    async with httpx.AsyncClient(timeout=600) as client:
        with open(audio_path, "rb") as f:
            resp = await client.post(
                f"{server_url}/v1/audio/transcriptions",
                files={"file": f},
                data={"model": "paraformer-zh", "language": "zh"},
            )
        resp.raise_for_status()
        data = resp.json()
    text = data.get("text", "")
    segments = data.get("segments", [])
    if segments:
        return [
            Subtitle(index=i + 1, start_time=s.get("start", 0), end_time=s.get("end", 0), text=s.get("text", ""))
            for i, s in enumerate(segments)
        ]
    return [Subtitle(index=1, start_time=0, end_time=0, text=text)]


def detect_silence(audio_path: str | Path, *, min_duration: float = 2.0) -> list[dict]:
    cmd = [
        "ffmpeg", "-i", str(audio_path),
        "-af", f"silencedetect=noise=-30dB:d={min_duration}",
        "-f", "null", "-",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    silences = []
    starts: list[float] = []
    ends: list[float] = []
    for line in result.stderr.splitlines():
        if "silence_start:" in line:
            m = _parse_value(line, "silence_start:")
            if m is not None:
                starts.append(m)
        if "silence_end:" in line:
            m = _parse_value(line, "silence_end:")
            if m is not None:
                ends.append(m)
    for s, e in zip(starts, ends):
        silences.append({"start_time": s, "end_time": e, "duration": e - s})
    return silences


def _parse_value(line: str, prefix: str) -> float | None:
    idx = line.find(prefix)
    if idx < 0:
        return None
    try:
        return float(line[idx + len(prefix) :].strip().split()[0])
    except (ValueError, IndexError):
        return None
