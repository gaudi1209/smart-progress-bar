"use client";

import { useState, useRef, useEffect, useMemo } from "react";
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
  btnPrimary: { padding: "0 20px", height: 40, border: "1px solid #7d9d9c", borderRadius: 6, fontSize: 14, fontWeight: 500, cursor: "pointer", background: "#7d9d9c", color: "#fff", transition: "background 0.2s", display: "inline-flex", alignItems: "center", justifyContent: "center", WebkitAppearance: "none", boxSizing: "border-box", flexShrink: 0 } as React.CSSProperties,
  btnSuccess: { padding: "0 20px", height: 40, border: "1px solid #8b9a7d", borderRadius: 6, fontSize: 14, fontWeight: 500, cursor: "pointer", background: "#8b9a7d", color: "#fff", transition: "background 0.2s", display: "inline-flex", alignItems: "center", justifyContent: "center", WebkitAppearance: "none", boxSizing: "border-box", flexShrink: 0 } as React.CSSProperties,
  btnOutline: { padding: "0 20px", height: 40, border: "1px solid #d4d2cd", borderRadius: 6, fontSize: 14, fontWeight: 500, cursor: "pointer", background: "#fefefe", color: "#6b6966", transition: "background 0.2s", display: "inline-flex", alignItems: "center", justifyContent: "center", WebkitAppearance: "none", boxSizing: "border-box", flexShrink: 0 } as React.CSSProperties,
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
  const [subView, setSubView] = useState<"list" | "edit">("list");
  const [burnSubs, setBurnSubs] = useState(true);
  const [editingSubIdx, setEditingSubIdx] = useState<number | null>(null);
  const [editingSubText, setEditingSubText] = useState("");
  const [summaryText, setSummaryText] = useState("");
  const [summaryChapters, setSummaryChapters] = useState<ChapterData[]>([]);
  const [subPanel, setSubPanel] = useState<"subs" | "summary">("subs");
  const [summarizing, setSummarizing] = useState(false);
  const subSegments = useMemo(() => parseSrt(subtitleText), [subtitleText]);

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
  const videoRef = useRef<HTMLVideoElement>(null);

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

  async function handleSummary() {
    if (!info) return;
    setSummarizing(true);
    setProgressActive(true);
    setProgressText("正在生成 AI 纪要...");
    try {
      const result = await api.summary(info.id);
      setSummaryText(result.summary || "");
      setSummaryChapters(result.chapters || []);
      setSubPanel("summary");
    } catch (e) { alert("纪要生成失败: " + (e as Error).message); }
    finally { setSummarizing(false); setProgressActive(false); }
  }

  function handleChaptersFromSummary() {
    if (!summaryChapters.length) { alert("请先生成 AI 纪要"); return; }
    setChapters(summaryChapters);
    const lines = summaryChapters.map((c) => `${fmt(c.start_time)} ${c.title}`);
    setOverviewText(lines.join("\n"));
    if (info) {
      api.updateChapters(info.id, { chapters: summaryChapters, duration: info.duration || 0 }).catch(() => {});
    }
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
    try {
      // 确保 chapters 已保存到后端
      if (chapters.length > 0) {
        await api.updateChapters(info.id, { chapters, duration: info.duration || 0 });
      }
      await api.generateBar(info.id);
      setPreviewUrl(api.getPreviewUrl(info.id) + "&t=" + Date.now());
      setProgressPct(100);
    }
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

  interface SubSegment { start: number; end: number; text: string; }

  function parseSrt(text: string): SubSegment[] {
    const blocks = text.trim().split(/\n\s*\n/);
    const segs: SubSegment[] = [];
    for (const block of blocks) {
      const lines = block.split("\n");
      const timeLine = lines.find((l) => l.includes("-->"));
      if (!timeLine) continue;
      const m = timeLine.match(/(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[,.](\d{3})/);
      if (!m) continue;
      const start = +m[1] * 3600 + +m[2] * 60 + +m[3] + +m[4] / 1000;
      const end = +m[5] * 3600 + +m[6] * 60 + +m[7] + +m[8] / 1000;
      const txt = lines.slice(lines.indexOf(timeLine) + 1).join(" ").trim();
      if (txt) segs.push({ start, end, text: txt });
    }
    return segs;
  }

  function seekTo(t: number) {
    const v = videoRef.current;
    if (v) { v.currentTime = t; v.play().catch(() => {}); }
  }

  function updateSubSegment(idx: number, newText: string) {
    const segs = parseSrt(subtitleText);
    if (idx >= segs.length) return;
    segs[idx].text = newText;
    // 重建 SRT 文本
    const lines = segs.map((s, i) => `${i + 1}\n${fmtSrt(s.start)} --> ${fmtSrt(s.end)}\n${s.text}`);
    setSubtitleText(lines.join("\n\n"));
    // 异步保存到后端
    if (info) {
      api.uploadSubtitles(info.id, segs.map((s, i) => ({ index: i + 1, start_time: s.start, end_time: s.end, text: s.text }))).catch(() => {});
    }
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
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16, flexWrap: "wrap", gap: 8 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
          <button style={{ ...S.btnOutline }} onClick={() => inputRef.current?.click()} disabled={uploading}>
            {uploading ? "上传中..." : "上传文件"}
          </button>
          <input ref={inputRef} type="file" accept=".srt,.vtt,.ass,.ssa,.mp4,.mov,.webm,.mkv,.avi" style={{ display: "none" }} onChange={(e) => { if (e.target.files?.[0]) handleFile(e.target.files[0]); }} />
          {info && <span style={{ fontSize: 13, color: "#6b6966" }}>{info.source_name} | {fmt(info.duration)}</span>}
        </div>
        <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
          {info?.source_type === "video" && (
            <button style={{ ...S.btnPrimary, ...(transcribing ? S.disabled : {}) }} onClick={handleTranscribe} disabled={transcribing}>
              {transcribing ? "提取中..." : "提取字幕"}
            </button>
          )}
          <button style={{ ...S.btnPrimary, ...(summarizing || !info ? S.disabled : {}) }} onClick={handleSummary} disabled={summarizing || !info}>
            {summarizing ? "纪要中..." : "AI 纪要"}
          </button>
          <button style={{ ...S.btnPrimary, ...(analyzing || !info ? S.disabled : {}) }} onClick={() => handleAnalyze("ai")} disabled={analyzing || !info}>
            {analyzing ? "分析中..." : "AI 章节"}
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
          <button style={{ ...(burnSubs ? S.btnSuccess : S.btnOutline) }} onClick={() => setBurnSubs(!burnSubs)}>
            {burnSubs ? "✓ 渲染字幕" : "渲染字幕"}
          </button>
          <button style={{ ...S.btnPrimary, ...(!info ? S.disabled : {}) }} onClick={async () => {
            if (!info) return;
            let timer: ReturnType<typeof setInterval> | null = null;
            try {
              setGenerating(true);
              setProgressActive(true);
              setProgressPct(0);
              setProgressText("正在合成视频...");
              timer = setInterval(() => setProgressPct((p) => Math.min(p + Math.random() * 2, 90)), 1000);
              await api.compose(info.id, "morandi-teal", "top", burnSubs);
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
          <video ref={videoRef} src={api.getDownloadUrl(info.id, info.source_name)} style={{ width: "100%", height: "100%", objectFit: "contain" }} controls crossOrigin="anonymous">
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
          {/* 字幕/纪要 面板 */}
          <div style={{ background: "#fefefe", border: "1px solid #e8e6e1", borderRadius: 6, display: "flex", flexDirection: "column", flex: 1, overflow: "hidden" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "8px 16px", borderBottom: "1px solid #e8e6e1", flexShrink: 0, gap: 8, flexWrap: "wrap" }}>
              <div style={{ display: "flex", gap: 4 }}>
                <button style={{ ...S.btnOutline, height: 32, padding: "0 14px", fontSize: 13, ...(subPanel === "subs" ? { background: "#7d9d9c", color: "#fff", border: "1px solid #7d9d9c" } : {}) }} onClick={() => setSubPanel("subs")}>字幕</button>
                <button style={{ ...S.btnOutline, height: 32, padding: "0 14px", fontSize: 13, ...(subPanel === "summary" ? { background: "#7d9d9c", color: "#fff", border: "1px solid #7d9d9c" } : {}) }} onClick={() => setSubPanel("summary")}>AI 纪要</button>
              </div>
              {subPanel === "subs" ? (
                <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                  <button style={{ ...S.btnOutline, height: 32, padding: "0 14px", fontSize: 13 }} onClick={async () => { const t = await loadFile(".srt,.SRT"); if (t) setSubtitleText(t); }}>载入</button>
                  <button style={{ ...S.btnOutline, height: 32, padding: "0 14px", fontSize: 13 }} onClick={() => saveFile(subtitleText, "subtitles.srt", [{ description: "SRT 字幕", accept: { "text/plain": [".srt"] } }])} disabled={!subtitleText}>保存SRT</button>
                </div>
              ) : (
                <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                  <button style={{ ...S.btnOutline, height: 32, padding: "0 14px", fontSize: 13 }} onClick={handleChaptersFromSummary} disabled={!summaryChapters.length}>导入章节</button>
                  <button style={{ ...S.btnOutline, height: 32, padding: "0 14px", fontSize: 13 }} onClick={() => saveFile(summaryText, "summary.md", [{ description: "Markdown", accept: { "text/markdown": [".md"] } }])} disabled={!summaryText}>保存MD</button>
                </div>
              )}
            </div>
            {subPanel === "summary" ? (
              <div style={{ flex: 1, overflowY: "auto", padding: 16, fontSize: 14, lineHeight: 1.8, color: "#4a4a47" }}>
                {summaryText ? (
                  <div>{summaryText.split("\n").map((line, i) => <p key={i} style={{ margin: "0 0 8px" }}>{line}</p>)}</div>
                ) : (
                  <div style={{ color: "#9a9895", textAlign: "center", paddingTop: 40 }}>点击顶部"AI 纪要"按钮生成</div>
                )}
              </div>
            ) : (
            <div style={{ flex: 1, overflowY: "auto", padding: "4px 0" }}>
              {subSegments.length === 0 ? (
                <div style={{ padding: 16, color: "#9a9895", fontSize: 13, textAlign: "center" }}>无字幕数据，请先提取或载入</div>
              ) : subSegments.map((seg, i) => (
                <div key={i} style={{ borderBottom: "1px solid #f0eeea", padding: "6px 16px", fontSize: 13, color: "#4a4a47", display: "flex", gap: 8, alignItems: "flex-start" }}>
                  <span onClick={() => seekTo(seg.start)} style={{ color: "#7d9d9c", fontFamily: "monospace", fontSize: 12, cursor: "pointer", flexShrink: 0, paddingTop: 2 }}>{fmt(seg.start)}</span>
                  {editingSubIdx === i ? (
                    <>
                      <textarea
                        value={editingSubText}
                        onChange={(e) => setEditingSubText(e.target.value)}
                        autoFocus
                        rows={2}
                        style={{ flex: 1, padding: "4px 8px", border: "1px solid #7d9d9c", borderRadius: 4, fontSize: 13, fontFamily: "inherit", color: "#4a4a47", outline: "none", resize: "vertical", boxSizing: "border-box" }}
                      />
                      <button style={{ ...S.btnSuccess, padding: "4px 10px", fontSize: 12, flexShrink: 0 }} onClick={() => { updateSubSegment(i, editingSubText); setEditingSubIdx(null); }}>确定</button>
                      <button style={{ ...S.btnOutline, padding: "4px 10px", fontSize: 12, flexShrink: 0 }} onClick={() => setEditingSubIdx(null)}>取消</button>
                    </>
                  ) : (
                    <>
                      <span onClick={() => seekTo(seg.start)} style={{ flex: 1, cursor: "pointer", lineHeight: 1.5 }}>{seg.text}</span>
                      <button style={{ ...S.btnOutline, padding: "2px 8px", fontSize: 11, flexShrink: 0 }} onClick={() => { setEditingSubIdx(i); setEditingSubText(seg.text); }}>编辑</button>
                    </>
                  )}
                </div>
              ))}
            </div>
            )}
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
