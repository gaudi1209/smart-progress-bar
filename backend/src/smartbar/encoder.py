import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Callable

from PIL import Image

FrameRenderer = Callable[[float], Image.Image]
ProgressCallback = Callable[[int, int], None]


class VideoEncoder:
    def __init__(self, width: int, height: int, fps: int = 2):
        self.width = width
        self.height = height
        self.fps = fps

    def encode(
        self,
        duration: float,
        render_frame: FrameRenderer,
        output_path: str | Path,
        *,
        format: str = "mp4",
        progress_callback: ProgressCallback | None = None,
    ) -> Path:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        total_frames = max(1, int(duration * self.fps))
        cmd = self._build_ffmpeg_cmd(output_path, format)
        stderr_log = tempfile.NamedTemporaryFile(mode="w", suffix=".log", delete=False, encoding="utf-8")
        try:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=stderr_log,
            )
            for frame_num in range(total_frames):
                t = frame_num / self.fps
                img = render_frame(t)
                proc.stdin.write(img.tobytes())
                if progress_callback and frame_num % max(1, self.fps) == 0:
                    progress_callback(frame_num, total_frames)
            proc.stdin.close()
            proc.wait()
            if proc.returncode != 0:
                stderr_log.close()
                err_text = Path(stderr_log.name).read_text(encoding="utf-8", errors="replace")[-500:]
                raise RuntimeError(f"FFmpeg 编码失败 (code {proc.returncode}): {err_text}")
        finally:
            stderr_log.close()
            Path(stderr_log.name).unlink(missing_ok=True)
        return output_path

    def encode_parallel(
        self,
        duration: float,
        render_frame: FrameRenderer,
        render_frame_bytes: Callable,
        render_args: tuple,
        output_path: str | Path,
        *,
        format: str = "mp4",
        progress_callback: ProgressCallback | None = None,
        batch_size: int = 64,
    ) -> Path:
        """多进程并行渲染帧，再喂给 ffmpeg 编码。

        render_frame_bytes: 模块级函数，签名 (frame_args_tuple) -> bytes
        render_args: 传给 render_frame_bytes 的基础参数（不含 t），
                     每帧会自动追加 (t,) 组成 (render_args..., t)
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        total_frames = max(1, int(duration * self.fps))
        cmd = self._build_ffmpeg_cmd(output_path, format)

        stderr_log = tempfile.NamedTemporaryFile(mode="w", suffix=".log", delete=False, encoding="utf-8")
        try:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=stderr_log,
            )
            num_workers = min(4, total_frames)
            with ProcessPoolExecutor(max_workers=num_workers) as pool:
                batch_start = 0
                futures = []
                while batch_start < total_frames:
                    batch_end = min(batch_start + batch_size, total_frames)
                    # 每帧参数 = render_args + (t,)
                    batch_args = [
                        (*render_args, frame_num / self.fps)
                        for frame_num in range(batch_start, batch_end)
                    ]
                    futures.append(pool.submit(_render_batch, render_frame_bytes, batch_args))
                    batch_start = batch_end

                done = 0
                for future in futures:
                    for frame_bytes in future.result():
                        proc.stdin.write(frame_bytes)
                        done += 1
                        if progress_callback and done % max(1, self.fps) == 0:
                            progress_callback(done, total_frames)

            proc.stdin.close()
            proc.wait()
            if proc.returncode != 0:
                stderr_log.close()
                err_text = Path(stderr_log.name).read_text(encoding="utf-8", errors="replace")[-500:]
                raise RuntimeError(f"FFmpeg 编码失败 (code {proc.returncode}): {err_text}")
        finally:
            stderr_log.close()
            Path(stderr_log.name).unlink(missing_ok=True)
        return output_path

    def _build_ffmpeg_cmd(self, output_path: Path, format: str) -> list[str]:
        codec, pix_fmt = ("libx264", "yuv420p") if format == "mp4" else ("png", "rgba")
        cmd = [
            "ffmpeg", "-y",
            "-f", "rawvideo", "-vcodec", "rawvideo",
            "-s", f"{self.width}x{self.height}",
            "-pix_fmt", "rgba",
            "-r", str(self.fps),
            "-i", "-",
            "-c:v", codec,
            "-pix_fmt", pix_fmt,
        ]
        if format == "mp4":
            cmd.extend(["-preset", "fast", "-crf", "23", "-movflags", "+faststart"])
        cmd.append(str(output_path))
        return cmd


def hex_to_rgba(hex_color: str) -> tuple[int, int, int, int]:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return (r, g, b, 255)


def get_font(size: int):
    from PIL import ImageFont
    candidates = _font_paths()
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _font_paths() -> list[str]:
    if sys.platform == "win32":
        return [
            "C:/Windows/Fonts/msyh.ttc",
            "C:/Windows/Fonts/msyhbd.ttc",
            "C:/Windows/Fonts/simhei.ttf",
        ]
    if sys.platform == "darwin":
        return ["/System/Library/Fonts/PingFang.ttc", "/System/Library/Fonts/STHeiti Light.ttc"]
    return ["/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"]


def _render_batch(render_fn: Callable, batch_args: list) -> list[bytes]:
    """在子进程中渲染一批帧，返回字节列表"""
    return [render_fn(args) for args in batch_args]
