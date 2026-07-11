import subprocess
import tempfile
from pathlib import Path

from .chapters import format_ffmetadata
from .models import Chapter


def _probe_size(video_path: Path) -> tuple[int, int]:
    """获取视频宽高"""
    cmd = ["ffprobe", "-v", "error", "-select_streams", "v:0",
           "-show_entries", "stream=width,height", "-of", "csv=p=0", str(video_path)]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    w, h = result.stdout.strip().split(",")
    return int(w), int(h)


def compose(
    video_path: str | Path,
    bar_path: str | Path,
    output_path: str | Path,
    *,
    position: str = "top",
) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    video_w, video_h = _probe_size(Path(video_path))

    # 显式把 bar 缩放到视频宽度、高度 90px，再 vstack 垂直堆叠（不遮挡原视频）
    if position == "top":
        filter_complex = f"[1:v]scale={video_w}:90[bar];[bar][0:v]vstack=inputs=2"
    else:
        filter_complex = f"[1:v]scale={video_w}:90[bar];[0:v][bar]vstack=inputs=2"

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
