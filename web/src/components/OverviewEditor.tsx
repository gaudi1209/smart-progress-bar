"use client";

import { useState, useEffect } from "react";

export default function OverviewEditor({
  initialText,
  onApply,
}: {
  initialText: string;
  onApply: (text: string) => void;
}) {
  const [text, setText] = useState(initialText);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    setText(initialText);
  }, [initialText]);

  function handleCopy() {
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <div style={{ background: "#fefefe", border: "1px solid #e8e6e1", borderRadius: 6 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "12px 16px", borderBottom: "1px solid #e8e6e1" }}>
        <h3 style={{ fontSize: 16, fontWeight: 500, color: "#4a4a47", margin: 0 }}>章节概述</h3>
        <div style={{ display: "flex", gap: 8 }}>
          <button className="btn btn-outline" style={{ fontSize: 13, padding: "6px 12px" }} onClick={handleCopy}>
            {copied ? "已复制" : "复制 B 站格式"}
          </button>
          <button className="btn btn-primary" style={{ fontSize: 13, padding: "6px 12px" }} onClick={() => onApply(text)}>
            应用到进度条
          </button>
        </div>
      </div>
      <textarea
        value={text}
        onChange={(e) => setText(e.target.value)}
        style={{
          width: "100%",
          minHeight: 240,
          padding: 16,
          border: "none",
          resize: "vertical",
          fontFamily: "'Microsoft YaHei', monospace",
          fontSize: 14,
          lineHeight: 1.8,
          color: "#4a4a47",
          outline: "none",
          boxSizing: "border-box",
        }}
        placeholder={"00:00 开场介绍\n02:30 背景说明\n05:45 核心内容\n10:20 实战演示\n14:00 总结回顾"}
      />
      <div style={{ padding: "8px 16px", borderTop: "1px solid #e8e6e1", fontSize: 12, color: "#9a9895" }}>
        每行格式: MM:SS 章节标题 — 可直接粘贴到 B 站视频简介
      </div>
    </div>
  );
}
