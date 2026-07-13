import json
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response

from ..bar import generate_bar, render_preview
from ..chapters import detect_suspicious, extract_ai, extract_auto, validate
from ..composer import add_chapters, compose
from ..config import get_outputs_dir, get_projects_dir, get_settings
from ..models import AppConfig, Chapter, ChapterOverview, ProjectInfo, VideoConfig
from ..parser import estimate_duration, parse_file
from ..themes import get_theme, list_themes
from ..trimmer import trim_by_chapters

router = APIRouter()


# === 项目管理 ===


@router.post("/projects")
async def create_project(file: UploadFile = File(...)):
    name = file.filename or "unknown"
    suffix = Path(name).suffix.lower()
    pid = uuid.uuid4().hex[:12]
    pdir = get_projects_dir() / pid
    pdir.mkdir(parents=True)

    src_path = pdir / name
    content = await file.read()
    src_path.write_bytes(content)

    source_type = "subtitle" if suffix in (".srt", ".vtt", ".ass", ".ssa") else "video"
    duration = 0.0
    subtitles = []

    if source_type == "subtitle":
        subtitles = parse_file(src_path)
        duration = estimate_duration(subtitles)
        _save_json(pdir / "subtitles.json", [s.model_dump() for s in subtitles])

    info = ProjectInfo(id=pid, source_type=source_type, source_name=name, duration=duration, created_at=datetime.now().isoformat())
    _save_json(pdir / "info.json", info.model_dump())
    return info.model_dump()


@router.get("/projects/{pid}")
def get_project(pid: str):
    info = _load_project_info(pid)
    return info.model_dump()


@router.delete("/projects/{pid}")
def delete_project(pid: str):
    import shutil
    pdir = get_projects_dir() / pid
    if pdir.exists():
        shutil.rmtree(pdir)
    return {"ok": True}


# === ASR 语音识别 ===


@router.post("/projects/{pid}/transcribe")
async def transcribe_project(pid: str):
    info = _load_project_info(pid)
    if info.source_type != "video":
        raise HTTPException(400, "只有视频文件需要语音识别")
    pdir = get_projects_dir() / pid

    # 已有字幕直接返回
    subs_path = pdir / "subtitles.json"
    if subs_path.exists():
        subs_data = _load_json(subs_path)
        if subs_data:
            return {"subtitles": len(subs_data), "duration": info.duration}

    from ..asr import extract_audio, transcribe
    video_path = pdir / info.source_name
    audio_path = pdir / "audio.wav"
    extract_audio(video_path, audio_path)
    settings = get_settings()
    try:
        subtitles = await transcribe(audio_path, server_url=settings.asr.server_url)
    except Exception as e:
        raise HTTPException(502, f"语音识别失败（请确认 FunASR 服务已启动 http://localhost:10095）: {e}") from e
    _save_json(pdir / "subtitles.json", [s.model_dump() for s in subtitles])
    info.duration = estimate_duration(subtitles)
    _save_json(pdir / "info.json", info.model_dump())
    return {"subtitles": len(subtitles), "duration": info.duration}


# === AI 章节分析 ===


@router.post("/projects/{pid}/summary")
async def summary_project(pid: str):
    """AI 纪要：生成总体概述 + 逻辑段落分割（带标题和时间）"""
    info = _load_project_info(pid)
    pdir = get_projects_dir() / pid
    subs_data = _load_json(pdir / "subtitles.json")
    if not subs_data:
        raise HTTPException(400, "没有字幕数据")
    from ..models import Subtitle
    from ..chapters import extract_summary_and_chapters
    subtitles = [Subtitle(**s) for s in subs_data]
    try:
        result = await extract_summary_and_chapters(subtitles, info.duration)
    except Exception as e:
        raise HTTPException(502, f"AI 纪要生成失败: {e}") from e
    _save_json(pdir / "summary.json", result)
    return result


@router.post("/projects/{pid}/analyze")
async def analyze_project(pid: str, mode: str = "ai", interval: int = 60):
    info = _load_project_info(pid)
    pdir = get_projects_dir() / pid
    subs_data = _load_json(pdir / "subtitles.json")
    if not subs_data:
        raise HTTPException(400, "没有字幕数据")
    from ..models import Subtitle
    subtitles = [Subtitle(**s) for s in subs_data]
    if mode == "ai":
        overview = await extract_ai(subtitles, info.duration)
    else:
        overview = extract_auto(subtitles, info.duration, interval)
    suspicious = detect_suspicious(subtitles, info.duration)
    _save_json(pdir / "chapters.json", overview.model_dump())
    _save_json(pdir / "suspicious.json", [s.model_dump() for s in suspicious])
    return {"overview": overview.to_bilibili(), "chapters": [c.model_dump() for c in overview.chapters], "suspicious": [s.model_dump() for s in suspicious]}


@router.put("/projects/{pid}/chapters")
def update_chapters(pid: str, overview: ChapterOverview):
    _load_project_info(pid)
    pdir = get_projects_dir() / pid
    _save_json(pdir / "chapters.json", overview.model_dump())
    return {"overview": overview.to_bilibili()}


# === 进度条生成 ===


@router.post("/projects/{pid}/generate-bar")
def gen_bar(pid: str, theme: str = "morandi-teal", format: str = "mp4", width: int = 1920, height: int = 90):
    info, chapters = _load_chapters(pid)
    pdir = get_projects_dir() / pid
    ext = "mov" if format == "mov" else "mp4"
    out_path = pdir / f"bar.{ext}"
    generate_bar(
        chapters, info.duration, out_path,
        video=VideoConfig(width=width, height=height),
        theme_name=theme, format=format,
    )
    return {"path": f"/api/projects/{pid}/download/bar.{ext}"}


@router.get("/projects/{pid}/preview-bar")
def preview_bar(pid: str, theme: str = "morandi-teal", progress: float = 0.42):
    info, chapters = _load_chapters(pid)
    png = render_preview(chapters, info.duration, progress, theme_name=theme)
    return Response(content=png, media_type="image/png")


# === 视频合成与裁剪 ===


@router.post("/projects/{pid}/compose")
def compose_project(pid: str, theme: str = "morandi-teal", position: str = "top", burn_subtitles: bool = True):
    info, chapters = _load_chapters(pid)
    pdir = get_projects_dir() / pid
    bar_path = pdir / "bar.mp4"
    # 每次合成都重新生成进度条，确保章节修改同步
    generate_bar(chapters, info.duration, bar_path, theme_name=theme)
    video_path = pdir / info.source_name
    if not video_path.exists():
        raise HTTPException(400, f"视频文件不存在: {info.source_name}")

    # 可选：生成字幕条（每次都重新生成，确保字幕修改同步）
    sub_path = None
    if burn_subtitles:
        subs_data = _load_json(pdir / "subtitles.json")
        if subs_data:
            from ..models import Subtitle
            from ..composer import _probe_size
            from ..bar import generate_subtitle_strip, SUB_HEIGHT
            subtitles = [Subtitle(**s) for s in subs_data]
            video_w, _ = _probe_size(video_path)
            sub_path = pdir / "sub_strip.mp4"
            generate_subtitle_strip(subtitles, info.duration, sub_path, width=video_w)

    out_path = pdir / "composed.mp4"
    try:
        compose(video_path, bar_path, out_path, position=position, sub_path=sub_path, sub_height=SUB_HEIGHT)
    except RuntimeError as e:
        raise HTTPException(500, f"视频合成失败: {e}") from e
    out_with_chapters = pdir / "final.mp4"
    try:
        add_chapters(out_path, chapters, out_with_chapters, duration=info.duration)
    except RuntimeError as e:
        import shutil
        shutil.copy2(out_path, out_with_chapters)
    return {"path": f"/api/projects/{pid}/download/final.mp4"}


@router.post("/projects/{pid}/upload-subtitles")
async def upload_subtitles(pid: str, payload: dict):
    """前端保存编辑后的字幕（覆盖 subtitles.json）"""
    _load_project_info(pid)
    pdir = get_projects_dir() / pid
    subs = payload.get("subtitles", [])
    _save_json(pdir / "subtitles.json", subs)
    return {"ok": True, "count": len(subs)}
async def upload_bar(pid: str, file: UploadFile = File(...)):
    """上传自定义进度条视频，覆盖自动生成的 bar.mp4"""
    _load_project_info(pid)
    pdir = get_projects_dir() / pid
    content = await file.read()
    (pdir / "bar.mp4").write_bytes(content)
    return {"ok": True, "size": len(content)}


@router.post("/projects/{pid}/trim")
def trim_project(pid: str):
    info, chapters = _load_chapters(pid)
    pdir = get_projects_dir() / pid
    video_path = pdir / info.source_name
    out_path = pdir / "trimmed.mp4"
    trim_by_chapters(video_path, chapters, out_path)
    return {"path": f"/api/projects/{pid}/download/trimmed.mp4"}


# === 下载 ===


@router.get("/projects/{pid}/download/{filename}")
def download_file(pid: str, filename: str):
    pdir = get_projects_dir() / pid
    fpath = pdir / filename
    if not fpath.exists():
        raise HTTPException(404, "文件不存在")
    return FileResponse(fpath, filename=filename)


@router.get("/projects/{pid}/subtitles.srt")
def download_srt(pid: str):
    _load_project_info(pid)
    pdir = get_projects_dir() / pid
    subs_data = _load_json(pdir / "subtitles.json")
    if not subs_data:
        raise HTTPException(404, "字幕不存在")
    lines = []
    for i, s in enumerate(subs_data):
        st = _fmt_srt(s.get("start_time", 0))
        et = _fmt_srt(s.get("end_time", 0))
        lines.append(f"{i + 1}\n{st} --> {et}\n{s.get('text', '')}\n")
    from fastapi.responses import Response
    return Response(content="\n".join(lines), media_type="text/plain; charset=utf-8", headers={"Content-Disposition": f"attachment; filename=subtitles.srt"})


def _fmt_srt(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    ms = int((sec % 1) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


# === B 站章节导出 ===


@router.get("/bilibili/{pid}")
def export_bilibili(pid: str):
    _, chapters = _load_chapters(pid)
    overview = ChapterOverview(chapters=chapters, duration=0)
    return Response(content=overview.to_bilibili(), media_type="text/plain")


# === 设置与主题 ===


@router.get("/settings")
def get_config():
    return get_settings().model_dump()


@router.put("/settings")
def update_config(config: AppConfig):
    _save_json(get_projects_dir().parent / "settings.json", config.model_dump())
    return {"ok": True}


@router.get("/themes")
def get_themes():
    return [{"name": t.name, "label": t.label} for t in list_themes()]


# === 辅助函数 ===


def _load_project_info(pid: str) -> ProjectInfo:
    pdir = get_projects_dir() / pid
    if not pdir.exists():
        raise HTTPException(404, "项目不存在")
    data = _load_json(pdir / "info.json")
    return ProjectInfo(**data)


def _load_chapters(pid: str) -> tuple[ProjectInfo, list[Chapter]]:
    info = _load_project_info(pid)
    pdir = get_projects_dir() / pid
    data = _load_json(pdir / "chapters.json")
    if not data or "chapters" not in data:
        raise HTTPException(400, "请先进行 AI 分析")
    overview = ChapterOverview(**data)
    return info, overview.chapters


def _save_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _load_json(path: Path):
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)
