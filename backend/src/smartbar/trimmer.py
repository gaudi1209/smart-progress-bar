import subprocess
import tempfile
from pathlib import Path

from .models import Chapter


def trim_by_chapters(
    video_path: str | Path,
    chapters: list[Chapter],
    output_path: str | Path,
) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    keep_chapters = [ch for ch in chapters if ch.action != "delete"]
    if not keep_chapters:
        raise ValueError("没有保留的章节")
    if len(keep_chapters) == 1:
        return _trim_single(video_path, keep_chapters[0], output_path)
    return _trim_and_concat(video_path, keep_chapters, output_path)


def _trim_single(video_path: str | Path, chapter: Chapter, output_path: Path) -> Path:
    cmd = [
        "ffmpeg", "-y",
        "-i", str(video_path),
        "-ss", str(chapter.start_time),
        "-to", str(chapter.end_time),
        "-c", "copy",
        str(output_path),
    ]
    subprocess.run(cmd, capture_output=True, check=True)
    return output_path


def _trim_and_concat(video_path: str | Path, chapters: list[Chapter], output_path: Path) -> Path:
    tmpdir = tempfile.mkdtemp()
    segments = []
    for i, ch in enumerate(chapters):
        seg_path = Path(tmpdir) / f"seg_{i:04d}.mp4"
        cmd = [
            "ffmpeg", "-y",
            "-i", str(video_path),
            "-ss", str(ch.start_time),
            "-to", str(ch.end_time),
            "-c", "copy",
            str(seg_path),
        ]
        subprocess.run(cmd, capture_output=True, check=True)
        segments.append(seg_path)

    concat_file = Path(tmpdir) / "concat.txt"
    with open(concat_file, "w", encoding="utf-8") as f:
        for seg in segments:
            f.write(f"file '{seg}'\n")

    cmd = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0",
        "-i", str(concat_file),
        "-c", "copy",
        str(output_path),
    ]
    subprocess.run(cmd, capture_output=True, check=True)
    for seg in segments:
        seg.unlink(missing_ok=True)
    concat_file.unlink(missing_ok=True)
    Path(tmpdir).rmdir()
    return output_path
