"use client";

import { useState, useEffect } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { api } from "@/lib/api";
import OverviewEditor from "@/components/OverviewEditor";
import VideoToolbar from "@/components/VideoToolbar";

interface ChapterData {
  title: string;
  start_time: number;
  end_time: number;
  summary: string;
  action: string;
}

export default function WorkspacePage() {
  const params = useParams();
  const pid = params.projectId as string;
  const [info, setInfo] = useState<any>(null);
  const [chapters, setChapters] = useState<ChapterData[]>([]);
  const [overviewText, setOverviewText] = useState("");
  const [previewUrl, setPreviewUrl] = useState("");
  const [analyzing, setAnalyzing] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [composing, setComposing] = useState(false);
  const [trimming, setTrimming] = useState(false);
  const [currentChapter, setCurrentChapter] = useState(0);
  const [playing, setPlaying] = useState(false);

  useEffect(() => {
    api.getProject(pid).then(setInfo).catch(console.error);
  }, [pid]);

  async function handleAnalyze(mode = "ai") {
    setAnalyzing(true);
    try {
      const result = await api.analyzeProject(pid, mode);
      setChapters(result.chapters);
      setOverviewText(result.overview);
      setPreviewUrl(api.getPreviewUrl(pid));
    } catch (e) {
      alert("分析失败: " + (e as Error).message);
    } finally {
      setAnalyzing(false);
    }
  }

  async function handleApply(text: string) {
    setOverviewText(text);
    const lines = text.trim().split("\n").filter(Boolean);
    const parsed = lines.map((line) => {
      const parts = line.trim().split(/\s+/, 2);
      if (parts.length < 2) return null;
      const timeParts = parts[0].split(":").map(Number);
      const start = timeParts.length === 2 ? timeParts[0] * 60 + timeParts[1] : timeParts[0] * 3600 + timeParts[1] * 60 + timeParts[2];
      return { title: parts[1], start_time: start, end_time: 0, summary: "", action: "keep" };
    }).filter(Boolean) as ChapterData[];
    for (let i = 0; i < parsed.length; i++) {
      if (i < parsed.length - 1) parsed[i].end_time = parsed[i + 1].start_time;
      else parsed[i].end_time = info?.duration || parsed[i].start_time + 60;
    }
    setChapters(parsed);
    await api.updateChapters(pid, { chapters: parsed, duration: info?.duration || 0 });
    setPreviewUrl(api.getPreviewUrl(pid) + "&t=" + Date.now());
  }

  async function handleGenerate() {
    setGenerating(true);
    try {
      await api.generateBar(pid);
      setPreviewUrl(api.getPreviewUrl(pid) + "&t=" + Date.now());
    } catch (e) {
      alert("生成失败: " + (e as Error).message);
    } finally {
      setGenerating(false);
    }
  }

  async function handleCompose() {
    setComposing(true);
    try {
      await api.compose(pid);
      window.open(api.getDownloadUrl(pid, "final.mp4"), "_blank");
    } catch (e) {
      alert("合成失败: " + (e as Error).message);
    } finally {
      setComposing(false);
    }
  }

  async function handleTrim() {
    setTrimming(true);
    try {
      await api.trim(pid);
      window.open(api.getDownloadUrl(pid, "trimmed.mp4"), "_blank");
    } catch (e) {
      alert("裁剪失败: " + (e as Error).message);
    } finally {
      setTrimming(false);
    }
  }

  function fmt(sec: number) {
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60);
    return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  }

  return (
    <div style={{ maxWidth: 1100, margin: "20px auto", padding: "0 20px" }}>
      {/* 顶部：项目信息 + 操作按钮 */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
        <div>
          <h2 style={{ fontSize: 20, fontWeight: 500, color: "#4a4a47", margin: 0 }}>
            {info?.source_name || "加载中..."}
          </h2>
          <p style={{ fontSize: 13, color: "#9a9895", margin: "4px 0 0" }}>
            时长: {info?.duration ? fmt(info.duration) : "-"} | 项目: {pid}
          </p>
        </div>
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <Link href="/" className="btn btn-outline" style={{ textDecoration: "none", fontSize: 13, padding: "6px 14px" }}>
            返回首页
          </Link>
          <button className="btn btn-primary" onClick={() => handleAnalyze("ai")} disabled={analyzing}>
            {analyzing ? "分析中..." : "AI 分析"}
          </button>
          <button className="btn btn-outline" onClick={() => handleAnalyze("auto")} disabled={analyzing}>
            自动分段
          </button>
        </div>
      </div>

      {/* 视频播放器区域 */}
      <div style={{
        background: "#1a1a1a",
        borderRadius: 6,
        marginBottom: 16,
        position: "relative",
        aspectRatio: "16/9",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        overflow: "hidden",
      }}>
        {info?.source_type === "video" ? (
          <video
            src={api.getDownloadUrl(pid, info.source_name)}
            style={{ width: "100%", height: "100%", objectFit: "contain" }}
            controls
          />
        ) : (
          <div style={{ textAlign: "center", color: "#9a9895" }}>
            <p style={{ fontSize: 16, margin: 0 }}>字幕文件模式</p>
            <p style={{ fontSize: 13, margin: "8px 0 0" }}>
              {info?.source_name} — {info?.duration ? fmt(info.duration) : ""}
            </p>
          </div>
        )}

        {/* 进度条叠加 */}
        {previewUrl && (
          <img
            src={previewUrl}
            alt="进度条"
            style={{ position: "absolute", top: 0, left: 0, width: "100%", height: 40, objectFit: "cover" }}
          />
        )}
      </div>

      {/* 视频工具条 */}
      <div style={{ marginBottom: 16 }}>
        <VideoToolbar
          onPlay={() => setPlaying(!playing)}
          onPrevChapter={() => setCurrentChapter(Math.max(0, currentChapter - 1))}
          onNextChapter={() => setCurrentChapter(Math.min(chapters.length - 1, currentChapter + 1))}
          onSave={handleCompose}
          onTrim={handleTrim}
          playing={playing}
          currentChapter={currentChapter}
          totalChapters={Math.max(chapters.length, 1)}
        />
      </div>

      {/* 两栏布局：概述编辑器 + 章节列表 */}
      <div style={{ display: "flex", gap: 16 }}>
        {/* 左栏：概述编辑器 */}
        <div style={{ flex: 2 }}>
          <OverviewEditor
            initialText={overviewText}
            onApply={handleApply}
          />
        </div>

        {/* 右栏：章节列表 + 生成按钮 */}
        <div style={{ flex: 1 }}>
          <div className="card" style={{ padding: 16 }}>
            <h3 style={{ fontSize: 16, fontWeight: 500, marginBottom: 12, color: "#4a4a47" }}>章节列表</h3>
            {chapters.length === 0 ? (
              <p style={{ fontSize: 13, color: "#9a9895", textAlign: "center", padding: "20px 0" }}>
                点击"AI 分析"或"自动分段"开始
              </p>
            ) : (
              chapters.map((ch, i) => (
                <div
                  key={i}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 8,
                    padding: "8px 10px",
                    background: i === currentChapter ? "#f0eeeb" : "transparent",
                    borderRadius: 4,
                    cursor: "pointer",
                    marginBottom: 2,
                  }}
                  onClick={() => setCurrentChapter(i)}
                >
                  <span style={{ fontFamily: "monospace", fontSize: 12, color: "#7d9d9c", minWidth: 42 }}>
                    {fmt(ch.start_time)}
                  </span>
                  <span style={{ fontSize: 13, color: "#4a4a47", flex: 1, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    {ch.title}
                  </span>
                </div>
              ))
            )}

            {chapters.length > 0 && (
              <div style={{ marginTop: 12, paddingTop: 12, borderTop: "1px solid #e8e6e1" }}>
                <button
                  className="btn btn-success"
                  style={{ width: "100%", fontSize: 13, padding: "8px 0" }}
                  onClick={handleGenerate}
                  disabled={generating}
                >
                  {generating ? "生成中..." : "生成进度条视频"}
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
