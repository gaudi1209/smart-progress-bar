"use client";

import Link from "next/link";

export default function Header() {
  return (
    <header
      style={{
        display: "flex",
        alignItems: "center",
        padding: "10px 20px",
        gap: 15,
        borderBottom: "1px solid #e8e6e1",
        background: "#fefefe",
      }}
    >
      <Link href="/" style={{ display: "flex", alignItems: "center", gap: 15, textDecoration: "none" }}>
        <img src="/images/高迪印章.png" alt="高迪" style={{ height: 40, width: "auto" }} />
        <img src="/images/高迪视频工具.png" alt="高迪视频工具" style={{ height: 40, width: "auto", objectFit: "contain" }} />
      </Link>
      <span style={{ fontSize: 14, color: "#9a9895" }}>智能进度条 · 字幕 · 概述</span>
    </header>
  );
}
