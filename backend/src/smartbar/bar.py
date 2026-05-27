from pathlib import Path

from PIL import Image, ImageDraw

from .encoder import VideoEncoder, get_font, hex_to_rgba, ProgressCallback
from .models import Chapter, ColorScheme, VideoConfig
from .themes import get_theme, DEFAULT_THEME

NUM_ROWS = 3


def render_bar_frame(
    chapters: list[Chapter],
    duration: float,
    current_time: float,
    video: VideoConfig,
    scheme: ColorScheme,
) -> Image.Image:
    w, h = video.width, video.height
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    row_h = h // NUM_ROWS
    font = get_font(max(12, int(row_h * 0.6)))

    for ch in chapters:
        _draw_chapter(draw, ch, duration, current_time, w, h, row_h, scheme, font)

    x = int(current_time / duration * w) if duration > 0 else 0
    draw.rectangle([x - 1, 0, x + 1, h], fill=hex_to_rgba(scheme.indicator))
    return img


def generate_bar(
    chapters: list[Chapter],
    duration: float,
    output_path: str | Path,
    *,
    video: VideoConfig | None = None,
    theme_name: str = DEFAULT_THEME,
    format: str = "mp4",
    progress_callback: ProgressCallback | None = None,
) -> Path:
    video = video or VideoConfig()
    theme = get_theme(theme_name)
    scheme = theme.scheme
    output_path = Path(output_path)
    encoder = VideoEncoder(video.width, video.height, video.fps)

    def render(t: float) -> Image.Image:
        return render_bar_frame(chapters, duration, t, video, scheme)

    return encoder.encode(duration, render, output_path, format=format, progress_callback=progress_callback)


def render_preview(
    chapters: list[Chapter],
    duration: float,
    progress: float = 0.42,
    *,
    video: VideoConfig | None = None,
    theme_name: str = DEFAULT_THEME,
) -> bytes:
    import io
    video = video or VideoConfig()
    theme = get_theme(theme_name)
    current_time = duration * progress
    img = render_bar_frame(chapters, duration, current_time, video, theme.scheme)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _draw_chapter(draw, ch: Chapter, duration: float, current_time: float, w: int, h: int, row_h: int, scheme: ColorScheme, font) -> None:
    x1 = int(ch.start_time / duration * w) if duration > 0 else 0
    x2 = int(ch.end_time / duration * w) if duration > 0 else 0
    cw = x2 - x1

    # 背景色
    if current_time >= ch.end_time:
        bg, fg = hex_to_rgba(scheme.played_bg), hex_to_rgba(scheme.played_text)
    elif current_time <= ch.start_time:
        bg, fg = hex_to_rgba(scheme.unplayed_bg), hex_to_rgba(scheme.unplayed_text)
    else:
        px = int(current_time / duration * w)
        draw.rectangle([x1, 0, px, h], fill=hex_to_rgba(scheme.played_bg))
        draw.rectangle([px, 0, x2, h], fill=hex_to_rgba(scheme.unplayed_bg))
        bg, fg = None, hex_to_rgba(scheme.played_text)

    if bg:
        draw.rectangle([x1, 0, x2, h], fill=bg)

    # 章节分隔线
    if ch.end_time < duration:
        draw.rectangle([x2 - 1, 0, x2, h], fill=hex_to_rgba(scheme.separator))

    if cw < 6:
        return

    pad = max(2, min(6, cw // 10))
    max_w = cw - pad * 2
    # 按字符逐个换行，从第一行开始往下排
    lines = _wrap_text(ch.title, draw, font, max_w, NUM_ROWS)

    bb = draw.textbbox((0, 0), "测", font=font)
    line_h = bb[3] - bb[1]

    for i, line in enumerate(lines):
        lb = draw.textbbox((0, 0), line, font=font)
        lw = lb[2] - lb[0]
        lx = x1 + (cw - lw) // 2
        # 从顶行开始，每行垂直居中在自己的行区内
        row_top = i * row_h
        ly = row_top + (row_h - line_h) // 2 - lb[1]
        draw.text((lx, ly), line, font=font, fill=fg)


def _wrap_text(text: str, draw, font, max_w: int, max_lines: int) -> list[str]:
    if not text:
        return [""]
    # 检查整体是否能放下
    bb = draw.textbbox((0, 0), text, font=font)
    if bb[2] - bb[0] <= max_w:
        return [text]

    # 逐字符换行
    lines = []
    remaining = text
    while remaining and len(lines) < max_lines:
        if len(lines) == max_lines - 1:
            # 最后一行，截断加..
            line = remaining
            bb = draw.textbbox((0, 0), line + "..", font=font)
            while bb[2] - bb[0] > max_w and len(line) > 1:
                line = line[:-1]
                bb = draw.textbbox((0, 0), line + "..", font=font)
            lines.append(line + "..")
            break
        # 找到当前行能放下的最大字符数
        line = ""
        for ch in remaining:
            test = line + ch
            bb = draw.textbbox((0, 0), test, font=font)
            if bb[2] - bb[0] > max_w:
                break
            line = test
        if not line:
            line = remaining[0]
        lines.append(line)
        remaining = remaining[len(line):]

    return lines
