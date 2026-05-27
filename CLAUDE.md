# 智能进度条 — CLAUDE.md

## 项目概述
AI 视频助手 — 语音识别 → 章节分析 → 概述标题 → 智能进度条

## 目录结构
```
智能进度条/
├── backend/         Python FastAPI 后端 (端口 8601)
├── web/             Next.js 前端 (端口 8600)
├── TASK.md          项目任务书
└── CLAUDE.md        本文件
```

## 技术栈
- 后端: uv + Python 3.14 + FastAPI + FFmpeg + Pillow
- 前端: Next.js + TypeScript + TailwindCSS v4
- AI: DeepSeek (OpenAI 兼容) / Ollama
- ASR: FunASR

## 命令
```bash
# 后端 (端口 8601)
cd backend && python -m uv run uvicorn smartbar.api:app --port 8601 --reload

# 前端 (端口 8600)
cd web && npm run dev -- -p 8600
```

## 风格规范
- 高迪简约优雅风格（莫兰迪色系）
- 无阴影、无渐变、圆角 6px
- 详见 TASK.md 第六章
