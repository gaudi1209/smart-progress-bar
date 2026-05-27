import subprocess
from pathlib import Path

import httpx

from .models import Subtitle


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


async def transcribe(audio_path: str | Path, *, server_url: str = "http://localhost:10095") -> list[Subtitle]:
    audio_path = Path(audio_path)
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
