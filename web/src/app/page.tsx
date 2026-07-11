"use client";

import { useState, useRef, useEffect } from "react";
import Link from "next/link";
import { api } from "@/lib/api";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8601";

interface ChapterData {
  title: string;
  start_time: number;
  end_time: number;
  summary: string;
  action: string;
}

const S = {
  btnPrimary: { padding: "10px 20px", border: "none", borderRadius: 6, fontSize: 14, fontWeight: 500, cursor: "pointer", background: "#7d9d9c", color: "#fff", transition: "background 0.2s", lineHeight: "1.4", display: "inline-flex", alignItems: "center", justifyContent: "center", WebkitAppearance: "none" } as React.CSSProperties,
  btnSuccess: { padding: "10px 20px", border: "none", borderRadius: 6, fontSize: 14, fontWeight: 500, cursor: "pointer", background: "#8b9a7d", color: "#fff", transition: "background 0.2s", lineHeight: "1.4", display: "inline-flex", alignItems: "center", justifyContent: "center", WebkitAppearance: "none" } as React.CSSProperties,
  btnOutline: { padding: "10px 20px", border: "1px solid #d4d2cd", borderRadius: 6, fontSize: 14, fontWeight: 500, cursor: "pointer", background: "#fefefe", color: "#6b6966", transition: "background 0.2s", lineHeight: "1.4", display: "inline-flex", alignItems: "center", justifyContent: "center", WebkitAppearance: "none" } as React.CSSProperties,
  disabled: { opacity: 0.5, cursor: "not-allowed" } as React.CSSProperties,
};

const STORAGE_KEY = "smartbar_state";

function loadState() {
  if (typeof window === "undefined") return null;
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch { return null; }
}

function saveState(data: Record<string, unknown>) {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(data)); } catch {}
}

export default function Home() {
  const [uploading, setUploading] = useState(false);
  const [info, setInfoState] = useState<any>(null);
  const [dragOver, setDragOver] = useState(false);
  const [chapters, setChapters] = useState<ChapterData[]>([]);
  const [subtitleText, setSubtitleText] = useState("");
  const [overviewText, setOverviewText] = useState("");
  const [previewUrl, setPreviewUrl] = useState("");
  const [analyzing, setAnalyzing] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [currentChapter, setCurrentChapter] = useState(0);
  const [copied, setCopied] = useState(false);
  const [progressText, setProgressText] = useState("");
  const [progressActive, setProgressActive] = useState(false);
  const [progressPct, setProgressPct] = useState(0);

  // mount 后恢复 localStorage 状态，避免 hydration 不匹配
  useEffect(() => {
    const saved = loadState();
    if (saved?.info) setInfoState(saved.info);
    if (saved?.chapters?.length) setChapters(saved.chapters);
    if (saved?.subtitleText) setSubtitleText(saved.subtitleText);
    if (saved?.overviewText) setOverviewText(saved.overviewText);
  }, []);
  const inputRef = useRef<HTMLInputElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  function setInfo(val: any) {
    setInfoState(val);
  }

  // 状态变化时自动持久化
  useEffect(() => {
    if (info || subtitleText || overviewText || chapters.length) {
      saveState({ info, chapters, subtitleText, overviewText });
    }
  }, [info, chapters, subtitleText, overviewText]);

  // 项目加载时自动载入已有字幕
  useEffect(() => {
    if (!info || subtitleText) return;
    const pid = info.id;
    fetch(`${API_BASE}/api/projects/${pid}/download/subtitles.json`)
      .then((r) => r.ok ? r.json() : null)
      .then((subs) => {
        if (!subs || !subs.length) return;
        const lines = subs.map((s: any, i: number) => {
          const st = fmtSrt(s.start_time);
          const et = fmtSrt(s.end_time);
          return `${i + 1}\n${st} --> ${et}\n${s.text}`;
        });
        setSubtitleText(lines.join("\n\n"));
      })
      .catch(() => {});
  }, [info]);

  async function saveFile(content: string, defaultName: string, types: FilePickerAcceptOption[]) {
    const baseName = (info?.source_name || defaultName).replace(/\.[^.]+$/, "");
    // 优先用 File System Access API（用户可选保存位置）
    if ("showSaveFilePicker" in window) {
      try {
        const handle = await (window as any).showSaveFilePicker({
          suggestedName: baseName,
          types,
        });
        const writable = await handle.createWritable();
        await writable.write(new Blob([content], { type: "text/plain;charset=utf-8" }));
        await writable.close();
        return;
      } catch { /* 用户取消 */ return; }
    }
    // 回退：传统下载
    const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = baseName;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  }

  async function handleFile(file: File) {
    setUploading(true);
    try { const project = await api.createProject(file); setInfo(project); }
    catch (e) { alert("上传失败: " + (e as Error).message); }
    finally { setUploading(false); }
  }

  async function handleTranscribe() {
    if (!info) return;
    setTranscribing(true);
    setProgressActive(true);
    setProgressText("正在提取字幕...");
    try {
      const result = await api.transcribe(info.id);
      setInfo({ ...info, duration: result.duration });
      // 加载字幕文本 (SRT 格式)
      const resp = await fetch(`${API_BASE}/api/projects/${info.id}/download/subtitles.json`);
      const subs = await resp.json();
      const lines = subs.map((s: any, i: number) => {
        const st = fmtSrt(s.start_time);
        const et = fmtSrt(s.end_time);
        return `${i + 1}\n${st} --> ${et}\n${s.text}`;
      });
      setSubtitleText(lines.join("\n\n"));
    } catch (e) { alert("提取失败: " + (e as Error).message); }
    finally { setTranscribing(false); setProgressActive(false); }
  }

  async function handleAnalyze(mode: string) {
    if (!info) return;
    setAnalyzing(true);
    setProgressActive(true);
    setProgressText("正在进行 AI 分析...");
    try {
      const result = await api.analyzeProject(info.id, mode);
      setChapters(result.chapters);
      setOverviewText(result.overview);
      setPreviewUrl(api.getPreviewUrl(info.id));
    } catch (e) { alert("分析失败: " + (e as Error).message); }
    finally { setAnalyzing(false); setProgressActive(false); }
  }

  async function handleApply() {
    if (!info || !textareaRef.current) return;
    const text = textareaRef.current.value;
    setOverviewText(text);
    const lines = text.trim().split("\n").filter(Boolean);
    const parsed = lines.map((line) => {
      const parts = line.trim().split(/\s+/, 2);
      if (parts.length < 2) return null;
      const tp = parts[0].split(":").map(Number);
      const start = tp.length === 2 ? tp[0] * 60 + tp[1] : tp[0] * 3600 + tp[1] * 60 + tp[2];
      return { title: parts[1], start_time: start, end_time: 0, summary: "", action: "keep" };
    }).filter(Boolean) as ChapterData[];
    for (let i = 0; i < parsed.length; i++) {
      parsed[i].end_time = i < parsed.length - 1 ? parsed[i + 1].start_time : (info.duration || parsed[i].start_time + 60);
    }
    setChapters(parsed);
    await api.updateChapters(info.id, { chapters: parsed, duration: info.duration || 0 });
    setPreviewUrl(api.getPreviewUrl(info.id) + "&t=" + Date.now());
  }

  async function handleGenerate() {
    if (!info) return;
    setGenerating(true);
    setProgressActive(true);
    setProgressPct(0);
    setProgressText("正在生成进度条视频...");
    const timer = setInterval(() => setProgressPct((p) => Math.min(p + Math.random() * 3, 90)), 500);
    try { await api.generateBar(info.id); setPreviewUrl(api.getPreviewUrl(info.id) + "&t=" + Date.now()); setProgressPct(100); }
    catch (e) { alert("生成失败: " + (e as Error).message); }
    finally { clearInterval(timer); setGenerating(false); setTimeout(() => setProgressActive(false), 1000); }
  }

  function fmt(sec: number) {
    return `${String(Math.floor(sec / 60)).padStart(2, "0")}:${String(Math.floor(sec % 60)).padStart(2, "0")}`;
  }

  function fmtSrt(sec: number) {
    const h = Math.floor(sec / 3600);
    const m = Math.floor((sec % 3600) / 60);
    const s = Math.floor(sec % 60);
    const ms = Math.floor((sec % 1) * 1000);
    return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")},${String(ms).padStart(3, "0")}`;
  }

  async function downloadBlob(blob: Blob, name: string, ext: string) {
    if ("showSaveFilePicker" in window) {
      try {
        const handle = await (window as any).showSaveFilePicker({
          suggestedName: name,
          types: [{ description: "File", accept: { "application/octet-stream": [ext] } }],
        });
        const writable = await handle.createWritable();
        await writable.write(blob);
        await writable.close();
        return;
      } catch { /* 用户取消或 COM 错误，回退 */ }
    }
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  }

  async function loadFile(accept: string): Promise<string | null> {
    if ("showOpenFilePicker" in window) {
      try {
        const [handle] = await (window as any).showOpenFilePicker({
          types: [{ description: "文件", accept: { "text/plain": accept.split(",").map(e => e.trim()) } }],
        });
        const file = await handle.getFile();
        return await file.text();
      } catch { return null; } // 用户取消
    }
    // 回退：动态创建 input
    return new Promise((resolve) => {
      const input = document.createElement("input");
      input.type = "file";
      input.accept = accept;
      input.onchange = () => {
        const file = input.files?.[0];
        if (!file) { resolve(null); return; }
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result as string);
        reader.readAsText(file);
      };
      input.click();
    });
  }

  return (
    <>
    <div style={{ maxWidth: 1100, margin: "20px auto", padding: "0 20px" }}>
      {/* 顶部按钮栏 */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <button style={{ ...S.btnOutline }} onClick={() => inputRef.current?.click()} disabled={uploading}>
            {uploading ? "上传中..." : "上传文件"}
          </button>
          <input ref={inputRef} type="file" accept=".srt,.vtt,.ass,.ssa,.mp4,.mov,.webm,.mkv,.avi" style={{ display: "none" }} onChange={(e) => { if (e.target.files?.[0]) handleFile(e.target.files[0]); }} />
          {info && <span style={{ fontSize: 13, color: "#6b6966" }}>{info.source_name} | {fmt(info.duration)}</span>}
        </div>
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          {info?.source_type === "video" && (
            <button style={{ ...S.btnPrimary, ...(transcribing ? S.disabled : {}) }} onClick={handleTranscribe} disabled={transcribing}>
              {transcribing ? "提取中..." : "提取字幕"}
            </button>
          )}
          <button style={{ ...S.btnPrimary, ...(analyzing || !info ? S.disabled : {}) }} onClick={() => handleAnalyze("ai")} disabled={analyzing || !info}>
            {analyzing ? "分析中..." : "AI 分析"}
          </button>
          <button style={{ ...S.btnSuccess, ...(generating || !chapters.length ? S.disabled : {}) }} onClick={handleGenerate} disabled={generating || !chapters.length}>
            {generating ? "生成中..." : "生成进度条"}
          </button>
          {info && (
            <button style={{ ...S.btnOutline }} onClick={async () => {
              try {
                const resp = await fetch(api.getDownloadUrl(info.id, "bar.mp4"));
                const blob = await resp.blob();
                const baseName = (info.source_name || "bar").replace(/\.[^.]+$/, "") + "_bar.mp4";
                await downloadBlob(blob, baseName, ".mp4");
              } catch (e) { alert("下载失败: " + (e as Error).message); }
            }}>下载进度条</button>
          )}
          <button style={{ ...S.btnPrimary, ...(!info ? S.disabled : {}) }} onClick={async () => {
            if (!info) return;
            let timer: ReturnType<typeof setInterval> | null = null;
            try {
              setGenerating(true);
              setProgressActive(true);
              setProgressPct(0);
              setProgressText("正在合成视频...");
              timer = setInterval(() => setProgressPct((p) => Math.min(p + Math.random() * 2, 90)), 1000);
              await api.compose(info.id);
              const resp = await fetch(api.getDownloadUrl(info.id, "final.mp4"));
              const blob = await resp.blob();
              const baseName = (info.source_name || "video").replace(/\.[^.]+$/, "") + "_composed.mp4";
              await downloadBlob(blob, baseName, ".mp4");
            } catch (e) { alert("合成失败: " + (e as Error).message); }
            finally { if (timer) clearInterval(timer); setProgressPct(100); setGenerating(false); setTimeout(() => setProgressActive(false), 1000); }
          }} disabled={!info}>合成视频</button>
          {info && (
            <button style={{ ...S.btnOutline, ...(!info ? S.disabled : {}) }} onClick={async () => {
              const input = document.createElement("input");
              input.type = "file";
              input.accept = "video/mp4,video/quicktime,video/x-matroska,.mp4,.mov,.mkv";
              input.onchange = async () => {
                const file = input.files?.[0];
                if (!file) return;
                try {
                  setUploading(true);
                  await api.uploadBar(info.id, file);
                  alert("进度条已载入，点击合成视频使用");
                } catch (e) { alert("载入失败: " + (e as Error).message); }
                finally { setUploading(false); }
              };
              input.click();
            }} disabled={uploading}>{uploading ? "载入中..." : "载入进度条"}</button>
          )}
          <Link href="/settings" style={{ ...S.btnOutline, textDecoration: "none" }}>
            设置
          </Link>
        </div>
      </div>

      {/* 进度指示条 */}
      {progressActive && (
        <div style={{ display: "flex", alignItems: "center", gap: 12, padding: "8px 0", marginBottom: 8 }}>
          <div style={{ flex: 1, height: 6, background: "#e8e6e1", borderRadius: 3, overflow: "hidden" }}>
            <div style={{ width: `${progressPct}%`, height: "100%", background: "#7d9d9c", borderRadius: 3, transition: "width 0.3s ease" }} />
          </div>
          <span style={{ fontSize: 13, color: "#7d9d9c", whiteSpace: "nowrap", minWidth: 80 }}>{Math.round(progressPct)}% {progressText}</span>
        </div>
      )}

      {/* 视频区域 */}
      <div
        onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => { e.preventDefault(); setDragOver(false); if (e.dataTransfer.files[0]) handleFile(e.dataTransfer.files[0]); }}
        style={{ background: dragOver ? "#2a2a2a" : "#1a1a1a", borderRadius: 6, marginBottom: 16, position: "relative", aspectRatio: "16/9", display: "flex", alignItems: "center", justifyContent: "center", overflow: "hidden", border: dragOver ? "2px dashed #7d9d9c" : "none", transition: "border 0.2s" }}
      >
        {info?.source_type === "video" ? (
          <video src={api.getDownloadUrl(info.id, info.source_name)} style={{ width: "100%", height: "100%", objectFit: "contain" }} controls crossOrigin="anonymous">
            <track kind="subtitles" label="中文字幕" srcLang="zh" src={`${API_BASE}/api/projects/${info.id}/subtitles.srt`} default />
          </video>
        ) : info ? (
          <div style={{ textAlign: "center", color: "#9a9895" }}>
            <p style={{ fontSize: 16, margin: 0 }}>{info.source_name}</p>
            <p style={{ fontSize: 13, margin: "8px 0 0" }}>{fmt(info.duration)}</p>
          </div>
        ) : (
          <div style={{ textAlign: "center", color: "#6b6966" }}>
            <p style={{ fontSize: 16, margin: 0 }}>拖拽文件到此处，或点击"上传文件"</p>
            <p style={{ fontSize: 13, margin: "8px 0 0", color: "#9a9895" }}>SRT/VTT/ASS 字幕 | MP4/MOV/WebM 视频</p>
          </div>
        )}
        {previewUrl && <img src={previewUrl} alt="进度条" style={{ position: "absolute", top: 0, left: 0, width: "100%", height: 40, objectFit: "cover" }} />}
      </div>

      {/* 视频工具条 */}
      {chapters.length > 0 && (
        <div style={{ display: "flex", alignItems: "center", gap: 10, padding: "10px 16px", background: "#fefefe", border: "1px solid #e8e6e1", borderRadius: 6, marginBottom: 16 }}>
          <button style={{ ...S.btnOutline }} onClick={() => setCurrentChapter(Math.max(0, currentChapter - 1))}>上一章节</button>
          <button style={{ ...S.btnPrimary }}>播放</button>
          <button style={{ ...S.btnOutline }} onClick={() => setCurrentChapter(Math.min(chapters.length - 1, currentChapter + 1))}>下一章节</button>
          <span style={{ fontSize: 13, color: "#9a9895" }}>章节 {currentChapter + 1} / {chapters.length}</span>
          <div style={{ flex: 1 }} />
          <button style={{ ...S.btnSuccess }} onClick={async () => { if (info) { await api.compose(info.id); window.open(api.getDownloadUrl(info.id, "final.mp4"), "_blank"); } }}>保存视频</button>
          <button style={{ ...S.btnOutline }} onClick={async () => { if (info) { await api.trim(info.id); window.open(api.getDownloadUrl(info.id, "trimmed.mp4"), "_blank"); } }}>按章节删减</button>
        </div>
      )}

      {/* 字幕 + 右侧章节概述 */}
      <div style={{ display: "flex", gap: 16, height: "calc(100vh - 400px)", minHeight: 400 }}>
        <div style={{ flex: 2, display: "flex" }}>
          {/* 字幕文本框 */}
          <div style={{ background: "#fefefe", border: "1px solid #e8e6e1", borderRadius: 6, display: "flex", flexDirection: "column", flex: 1, overflow: "hidden" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "12px 16px", borderBottom: "1px solid #e8e6e1", flexShrink: 0 }}>
              <h3 style={{ fontSize: 16, fontWeight: 500, color: "#4a4a47", margin: 0 }}>字幕</h3>
              <div style={{ display: "flex", gap: 8 }}>
                <button style={{ ...S.btnOutline, padding: "6px 14px", fontSize: 13 }} onClick={async () => { const t = await loadFile(".srt,.SRT"); if (t) setSubtitleText(t); }}>载入 SRT</button>
                <button style={{ ...S.btnOutline, padding: "6px 14px", fontSize: 13 }} onClick={() => saveFile(subtitleText, "subtitles.srt", [{ description: "SRT 字幕", accept: { "text/plain": [".srt"] } }])} disabled={!subtitleText}>保存 SRT</button>
              </div>
            </div>
            <textarea
              value={subtitleText}
              onChange={(e) => setSubtitleText(e.target.value)}
              onDragOver={(e) => { e.preventDefault(); e.stopPropagation(); }}
              onDrop={(e) => {
                e.preventDefault(); e.stopPropagation();
                const file = e.dataTransfer.files[0];
                if (!file) return;
                const reader = new FileReader();
                reader.onload = (ev) => setSubtitleText(ev.target?.result as string || "");
                reader.readAsText(file);
              }}
              style={{ width: "100%", flex: 1, padding: 16, border: "none", resize: "none", fontFamily: "monospace", fontSize: 13, lineHeight: 1.6, color: "#4a4a47", outline: "none", boxSizing: "border-box" }}
              placeholder={subtitleText ? "" : "拖拽 SRT 文件到此处，或上传视频后提取字幕"}
            />
          </div>
        </div>
        <div style={{ flex: 1, display: "flex" }}>
          {/* 章节概述 */}
          <div style={{ background: "#fefefe", border: "1px solid #e8e6e1", borderRadius: 6, display: "flex", flexDirection: "column", flex: 1, overflow: "hidden" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "12px 16px", borderBottom: "1px solid #e8e6e1", flexShrink: 0 }}>
              <h3 style={{ fontSize: 16, fontWeight: 500, color: "#4a4a47", margin: 0 }}>章节概述</h3>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                <button style={{ ...S.btnOutline, padding: "6px 14px", fontSize: 13 }} onClick={async () => { const t = await loadFile(".md,.txt"); if (t) setOverviewText(t); }}>载入 MD</button>
                <button style={{ ...S.btnOutline, padding: "6px 14px", fontSize: 13 }} onClick={() => saveFile(overviewText, "chapters.md", [{ description: "Markdown", accept: { "text/markdown": [".md"] } }])} disabled={!overviewText}>保存 MD</button>
                <button style={{ ...S.btnOutline, padding: "6px 14px", fontSize: 13 }} onClick={() => { navigator.clipboard.writeText(overviewText); setCopied(true); setTimeout(() => setCopied(false), 2000); }}>
                  {copied ? "已复制" : "复制 B 站"}
                </button>
                <button style={{ ...S.btnPrimary, padding: "6px 14px", fontSize: 13 }} onClick={handleApply}>应用</button>
              </div>
            </div>
            <textarea
              ref={textareaRef}
              value={overviewText}
              onChange={(e) => setOverviewText(e.target.value)}
              onDragOver={(e) => { e.preventDefault(); e.stopPropagation(); }}
              onDrop={(e) => {
                e.preventDefault(); e.stopPropagation();
                const file = e.dataTransfer.files[0];
                if (!file) return;
                const reader = new FileReader();
                reader.onload = (ev) => setOverviewText(ev.target?.result as string || "");
                reader.readAsText(file);
              }}
              style={{ width: "100%", flex: 1, padding: 16, border: "none", resize: "none", fontFamily: "'Microsoft YaHei', monospace", fontSize: 14, lineHeight: 1.8, color: "#4a4a47", outline: "none", boxSizing: "border-box" }}
              placeholder={"拖拽 MD 文件到此处，或点击 AI 分析生成\n\n00:00 开场介绍\n02:30 背景说明\n05:45 核心内容"}
            />
            <div style={{ padding: "8px 16px", borderTop: "1px solid #e8e6e1", fontSize: 12, color: "#9a9895", flexShrink: 0 }}>每行格式: MM:SS 章节标题</div>
          </div>
        </div>
      </div>
    </div>
    </>
  );
}
