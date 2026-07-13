# 智能进度条 · Smart Progress Bar

![高迪视频工具](docs/img1.png)

AI 视频助手 — 语音识别 → AI 纪要 → 章节分析 → 智能进度条 → 视频合成。

进度条兼容 B 站章节规范，章节元数据可嵌入视频文件供 PotPlayer 识别跳转。专为知识类视频、课程录像、会议录制设计。

---

## 核心功能

### 语音识别
- 上传视频自动提取音频，调用 FunASR 识别字幕
- 长视频按静音点智能切块，避免时间戳漂移
- 支持 SRT / VTT / ASS 字幕直接导入

### AI 纪要
- 一键生成详尽视频纪要（概述 + 15-30 个逻辑分段）
- 每段 100-200 字详析，不看视频也能完全理解内容
- 标题凝练（≤6 字），禁止并列结构，方便进度条跳转
- 可导出为 Markdown

### AI 章节
- 独立的章节分析，按语义转折分段
- 可从 AI 纪要一键导入段落标题
- 输出 B 站章节格式（`MM:SS 标题`），可直接粘贴到视频简介

### 智能进度条
- 透明背景章节进度条，叠加到视频顶部
- 三行文字排版，标题自动换行适应窄段
- 10 种莫兰迪配色主题
- 章节分隔线 + 进度指示线

### 视频合成
- 进度条 + 字幕条 vstack 到视频（不遮挡原画面）
- 底部黑底白字字幕行（可开关）
- 章节元数据嵌入（PotPlayer / B 站兼容）
- NVENC 硬件编码，无 GPU 自动回退 libx264

### 字幕编辑
- 列表模式：点击字幕跳转视频对应位置
- 内联编辑：每行点"编辑"直接修改，不跳转文本
- 修改后自动同步到合成视频

---

## 快速开始

### 环境要求
- Python 3.13+（推荐 3.14）
- Node.js 18+
- FFmpeg（在 PATH 中）
- NVIDIA GPU（可选，用于硬件加速编码）

### 安装
```bash
# 后端
cd backend
uv sync

# 前端
cd web
npm install
```

### 配置
复制 `backend/.env.example` 为 `backend/.env`，填入：
- `DEEPSEEK_API_KEY` — DeepSeek API 密钥
- FunASR 服务地址（默认 localhost:10095）

### 启动
双击 `start.bat`，自动启动三个服务：
- FunASR 语音识别服务（端口 10095）
- FastAPI 后端（端口 8601）
- Next.js 前端（端口 8700）

打开 http://localhost:8700 即可使用。

---

## 使用流程

```
上传视频/字幕
    │
    ├─ 视频文件 → 提取字幕（FunASR）
    └─ 字幕文件 → 直接导入
    │
AI 纪要（生成详尽概述 + 逻辑分段）
    │
    ├─ 导入章节 → 填入章节概述编辑器
    └─ 手动微调章节标题/时间
    │
AI 章节（可选，独立分析）
    │
生成进度条 → 合成视频
    │
    ├─ 顶部：章节进度条
    ├─ 中部：原视频
    └─ 底部：字幕条（黑底白字）
```

---

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端 | Python 3.14 · FastAPI · uv |
| ASR | FunASR（paraformer-zh + fsmn-vad） |
| AI | DeepSeek（OpenAI 兼容 API） |
| 视频处理 | FFmpeg · Pillow |
| 前端 | Next.js · TypeScript · TailwindCSS |
| 编码加速 | NVENC（GPU）/ libx264（CPU 回退） |

---

## 项目结构

```
智能进度条/
├── backend/
│   ├── src/smartbar/
│   │   ├── api/routes.py       # REST API 端点
│   │   ├── ai.py               # DeepSeek AI 集成
│   │   ├── asr.py              # FunASR 语音识别
│   │   ├── bar.py              # 进度条 + 字幕条渲染
│   │   ├── chapters.py         # 章节分析 + 纪要转换
│   │   ├── composer.py         # 视频合成
│   │   ├── encoder.py          # FFmpeg 编码器（多进程）
│   │   └── ...
│   └── asr_server.py           # FunASR 独立服务
├── web/
│   └── src/
│       ├── app/page.tsx        # 主界面
│       └── lib/api.ts          # API 客户端
├── start.bat                   # 一键启动
└── docs/                       # 文档配图
```

---

## 并行优化

- **ASR 切块**：多进程并行裁切音频（ProcessPoolExecutor）
- **ASR 识别**：并发请求 FunASR（信号量限流）
- **帧渲染**：4 进程并行渲染进度条/字幕条帧
- **视频编码**：NVENC 硬件加速，自动回退软编码

---

## 设计风格

高迪简约优雅风格 — 莫兰迪色系，无阴影、无渐变、圆角 6px。

![高迪视频工具](docs/img2.png)

---

## License

MIT
