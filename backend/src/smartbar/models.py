from pydantic import BaseModel, Field


class Subtitle(BaseModel):
    index: int = Field(..., description="字幕序号，从 1 开始")
    start_time: float = Field(..., ge=0, description="开始时间（秒）")
    end_time: float = Field(..., ge=0, description="结束时间（秒）")
    text: str = Field(..., description="字幕文本")


class Chapter(BaseModel):
    title: str = Field("", description="章节标题")
    start_time: float = Field(..., ge=0, description="开始时间（秒）")
    end_time: float = Field(..., ge=0, description="结束时间（秒）")
    summary: str = Field("", description="章节摘要")
    action: str = Field("keep", description="keep 或 delete")


class ChapterOverview(BaseModel):
    chapters: list[Chapter] = Field(default_factory=list)
    duration: float = Field(0, ge=0, description="视频总时长")

    def to_bilibili(self) -> str:
        lines = []
        for ch in self.chapters:
            m, s = divmod(int(ch.start_time), 60)
            lines.append(f"{m:02d}:{s:02d} {ch.title}")
        return "\n".join(lines)

    @classmethod
    def from_text(cls, text: str, duration: float = 0) -> "ChapterOverview":
        chapters = []
        for line in text.strip().splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split(None, 1)
            if len(parts) < 2:
                continue
            time_str, title = parts
            try:
                parts_t = time_str.split(":")
                if len(parts_t) == 2:
                    start = int(parts_t[0]) * 60 + int(parts_t[1])
                elif len(parts_t) == 3:
                    start = int(parts_t[0]) * 3600 + int(parts_t[1]) * 60 + int(parts_t[2])
                else:
                    continue
                chapters.append(Chapter(title=title, start_time=float(start), end_time=0))
            except ValueError:
                continue
        for i in range(len(chapters)):
            if i < len(chapters) - 1:
                chapters[i].end_time = chapters[i + 1].start_time
            else:
                chapters[i].end_time = duration if duration > 0 else chapters[i].start_time + 60
        return cls(chapters=chapters, duration=duration)


class SuspiciousSegment(BaseModel):
    type: str = Field(..., description="silence|empty|repeat")
    start_time: float = Field(..., ge=0)
    end_time: float = Field(..., ge=0)
    confidence: float = Field(0.8, ge=0, le=1)
    suggestion: str = Field("", description="AI 建议")


class ProjectInfo(BaseModel):
    id: str = Field(..., description="项目 ID")
    source_type: str = Field(..., description="video|subtitle")
    source_name: str = Field("", description="源文件名")
    duration: float = Field(0, ge=0)
    status: str = Field("created", description="created|transcribing|analyzing|ready|error")
    created_at: str = Field("", description="创建时间")


class VideoConfig(BaseModel):
    width: int = Field(1920, ge=100, le=4096)
    height: int = Field(90, ge=20, le=200)
    fps: int = Field(2, description="进度条帧率（进度条移动缓慢，2fps 足够）")


class ColorScheme(BaseModel):
    played_bg: str = "#7d9d9c"
    unplayed_bg: str = "#d4d2cd"
    played_text: str = "#fefefe"
    unplayed_text: str = "#4a4a47"
    indicator: str = "#8b9a7d"
    separator: str = "#fefefe"


class BarTheme(BaseModel):
    name: str = Field(..., description="主题名称")
    label: str = Field("", description="显示名称")
    scheme: ColorScheme = Field(default_factory=ColorScheme)


class AIProviderConfig(BaseModel):
    api_base: str = "https://api.deepseek.com"
    api_key: str = ""
    model: str = "deepseek-v4-flash"


class ASRConfig(BaseModel):
    engine: str = "funasr"
    server_url: str = "http://localhost:10095"


class AppConfig(BaseModel):
    ai: AIProviderConfig = Field(default_factory=AIProviderConfig)
    asr: ASRConfig = Field(default_factory=ASRConfig)
    ollama: AIProviderConfig = Field(
        default_factory=lambda: AIProviderConfig(
            api_base="http://localhost:11434/v1",
            api_key="ollama",
            model="qwen3",
        )
    )
