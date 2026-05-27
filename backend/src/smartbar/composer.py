import subprocess
import tempfile
from pathlib import Path

from .chapters import format_ffmetadata
from .models import Chapter


def compose(
    video_path: str | Path,
    bar_path: str | Path,
    output_path: str | Path,
    *,
    position: str = "top",
) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # 用 overlay 叠加进度条到视频上（而非 vstack）
    if position == "top":
        overlay_y = "0"
    else:
        overlay_y = "main_h-overlay_h"

    filter_complex = f"[0:v][1:v]overlay=0:{overlay_y}"

    # 先尝试 NVENC 硬件编码，失败则回退到 libx264
    hw_cmd = [
        "ffmpeg", "-y", "-hwaccel", "cuda",
        "-i", str(video_path),
        "-i", str(bar_path),
        "-filter_complex", filter_complex,
        "-c:a", "copy",
        "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "23",
        str(output_path),
    ]
    result = subprocess.run(hw_cmd, capture_output=True, check=False)
    if result.returncode == 0:
        return output_path

    # 硬件编码失败，回退到 libx264 软编码
    sw_cmd = [
        "ffmpeg", "-y",
        "-i", str(video_path),
        "-i", str(bar_path),
        "-filter_complex", filter_complex,
        "-c:a", "copy",
        "-c:v", "libx264", "-preset", "medium", "-crf", "23",
        str(output_path),
    ]
    result = subprocess.run(sw_cmd, capture_output=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed (code {result.returncode}): {result.stderr.decode('utf-8', errors='replace')[-500:]}")
    return output_path


def add_chapters(
    video_path: str | Path,
    chapters: list[Chapter],
    output_path: str | Path,
    *,
    duration: float,
) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    metadata = format_ffmetadata(chapters, duration)
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8") as f:
        f.write(metadata)
        meta_path = f.name
    try:
        cmd = [
            "ffmpeg", "-y",
            "-i", str(video_path),
            "-i", meta_path,
            "-map", "0",
            "-map_metadata", "1",
            "-c", "copy",
            "-movflags", "+faststart",
            str(output_path),
        ]
        subprocess.run(cmd, capture_output=True, check=True)
    finally:
        Path(meta_path).unlink(missing_ok=True)
    return output_path
