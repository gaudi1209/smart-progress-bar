# 智能进度条 — 项目任务书

> 创建日期: 2026-05-27
> 状态: 需求定义
> 前身: vmarker（完全重写，不继承代码）

---

## 一、产品定义

**名称**: 智能进度条（Smart Progress Bar）

**定位**: AI 视频助手 — 核心工作流：语音识别 → 内容分析 → 章节概述 → 标题命名 → 智能进度条生成。进度条必须兼容 B 站章节规范且能被 PotPlayer 识别播放。

**目标用户**: 视频创作者、知识类内容生产者、课程制作者

**发布形式**: 开源工具，支持自部署，默认本地使用

---

## 二、核心功能清单

### 2.1 视频输入与语音识别

| 功能 | 说明 | 优先级 |
|------|------|--------|
| 视频文件上传 | 支持常见格式 MP4/MOV/WebM/MKV/AVI，最大 4GB，最长 3 小时 | P0 |
| 多格式字幕输入 | 支持 SRT、VTT、ASS 格式导入 | P0 |
| FunASR 语音识别 | 默认使用阿里 FunASR 引擎，本地或远程部署 | P0 |
| 音频预处理 | 自动提取音频、降噪（可选） | P1 |

### 2.2 AI 智能分析

| 功能 | 说明 | 优先级 |
|------|------|--------|
| 视频结构分析 | 从字幕自动提取章节、标题、摘要、大纲 | P0 |
| **概述编辑器** | AI 生成的章节概述显示在独立文本框中，用户可手动编辑（增删章节、修改标题/时间），编辑结果直接应用到进度条 | P0 |
| 字幕润色 | AI 修正 ASR 识别错误，提升可读性 | P0 |
| 可疑段落检测 | 识别长时间无语音、内容空洞、重复等异常段落，标记并提示 | P1 |
| 学习材料生成 | AI 生成时间轴笔记、思维导图、知识卡片 | P1 |
| 视频推广素材 | AI 生成封面标题、视频描述、标签、关键帧推荐 | P2 |

### 2.3 进度条与视觉元素

| 功能 | 说明 | 优先级 |
|------|------|--------|
| 章节进度条视频 | 透明背景 RGBA，可叠加到任意视频 | P0 |
| 章节以标题命名 | 章节标签显示 AI 生成的语义标题，而非"章节 1" | P0 |
| **B 站章节规范** | 输出符合 B 站章节格式（`MM:SS 标题`），可直接粘贴到视频简介 | P0 |
| **PotPlayer 兼容** | 章节元数据嵌入视频文件（MKV/MP4 chapters），PotPlayer 可识别跳转 | P0 |
| 自动合成到视频 | 进度条直接烧录到原视频，一步完成 | P0 |
| 丰富视觉元素 | 时间轴、标题条、当前章节高亮等 | P1 |
| 高级样式定制 | 圆角、渐变、动画效果、图标等 | P2 |
| 主题系统 | 10+ 预设配色主题 + 自定义配色 | P1 |

### 2.4 视频编辑

| 功能 | 说明 | 优先级 |
|------|------|--------|
| 视频工具条 | 集成在播放器下方：播放/暂停、章节跳跃、保存视频、按章节删减 | P0 |
| 按章节删减视频 | 根据进度条章节选择要保留/删除的段落，重新编码输出 | P0 |
| 可疑段落处理 | 对 AI 检测到的可疑段落，用户确认后自动删除 | P1 |
| 章节时间调整 | 用户可手动微调章节起止时间 | P0 |
| 批量导出 | 按章节导出多个子视频 | P2 |

---

## 三、技术架构

### 3.1 整体架构

```
┌─────────────────────────────────────────────┐
│              Next.js 前端 (Web UI)           │
│   章节编辑器 · 进度条预览 · 视频管理 · 设置    │
└────────────────────┬────────────────────────┘
                     │ REST API
┌────────────────────┴────────────────────────┐
│            FastAPI 后端 (Python)              │
│                                              │
│  ┌──────────┐ ┌──────────┐ ┌──────────────┐ │
│  │ AI 引擎  │ │ ASR 引擎  │ │ 视频处理引擎  │ │
│  │DeepSeek  │ │ FunASR   │ │  FFmpeg      │ │
│  │Ollama    │ │          │ │  Pillow      │ │
│  │OpenAI兼容│ │          │ │              │ │
│  └──────────┘ └──────────┘ └──────────────┘ │
└──────────────────────────────────────────────┘
```

### 3.2 技术栈

| 层级 | 技术选型 | 说明 |
|------|----------|------|
| 后端运行时 | uv + Python >=3.13 | 包管理用 uv |
| 后端框架 | FastAPI + Uvicorn | 异步 API |
| 视频处理 | FFmpeg + Pillow | 视频编解码 + 帧渲染 |
| ASR 引擎 | FunASR（阿里） | 默认语音识别，可替换 |
| AI 文本模型 | DeepSeek v4 Flash | 默认，OpenAI 兼容 API |
| 本地 AI | Ollama | 可选本地推理 |
| 前端框架 | Next.js (App Router) | React SSR |
| 样式 | TailwindCSS v4 | 原子化 CSS |
| UI 组件 | shadcn/ui | Radix UI 基础组件 |
| 动效 | framer-motion | 交互动画 |

### 3.3 AI 模型配置

```yaml
# 文本 AI（结构分析、字幕润色、材料生成）
text_ai:
  default_provider: deepseek
  providers:
    deepseek:
      api_base: https://api.deepseek.com
      model: deepseek-v4-flash
    openai:
      api_base: https://api.openai.com/v1
      model: gpt-4o-mini
    ollama:
      api_base: http://localhost:11434/v1
      model: qwen3

# 语音识别（独立配置）
asr:
  default_engine: funasr
  engines:
    funasr:
      server_url: http://localhost:10095  # FunASR 服务端
      model: paraformer-zh
    whisper:
      api_base: https://api.openai.com/v1
      model: whisper-1
```

---

## 四、数据模型

### 4.1 核心实体

```
Project（项目）
├── source: Video | SubtitleFile       # 输入源
├── subtitles: list[Subtitle]          # 解析后的字幕
├── chapters: list[Chapter]            # AI 提取的章节
├── suspicious_segments: list[Segment] # 可疑段落
├── settings: ProjectSettings          # 项目配置
└── outputs: list[Output]              # 生成产物

Chapter（章节）
├── title: str          # AI 生成的语义标题
├── start_time: float   # 起始时间（秒）
├── end_time: float     # 结束时间（秒）
├── summary: str        # AI 生成的章节摘要
├── action: keep|delete # 用户操作：保留或删除
└── tags: list[str]     # 内容标签

Segment（可疑段落）
├── type: silence|empty|repeat  # 异常类型
├── start_time: float
├── end_time: float
├── confidence: float   # 置信度
└── suggestion: str     # AI 建议
```

---

## 五、API 设计

### 5.1 B 站章节规范 & PotPlayer 兼容

**B 站章节格式**（粘贴到视频简介即可识别）:
```
00:00 开场介绍
02:30 背景说明
05:45 核心内容
10:20 实战演示
14:00 总结回顾
```
- 格式：`MM:SS 标题`（时间与标题之间用空格分隔）
- 第一个章节必须从 `00:00` 开始
- 标题不超过 30 字
- B 站会自动在进度条上生成章节标记

**PotPlayer 兼容**:
- 将章节信息嵌入视频文件的元数据（MKV chapters / MP4 chapters）
- 使用 FFmpeg 的 `-metadata` 参数写入章节信息
- PotPlayer 可通过右键菜单 → 章节 → 跳转到指定章节
- MKV 格式：使用 XML 格式的 chapter 文件
- MP4 格式：使用 Nero chapter 格式

**概述编辑器格式**（内部格式，可导出为上述两种）:
```
00:00 开场介绍
02:30 背景说明
05:45 核心内容
```

### 5.2 核心端点

```
# 项目管理
POST   /api/projects                    # 创建项目（上传视频或字幕）
GET    /api/projects/{id}               # 获取项目状态
DELETE /api/projects/{id}               # 删除项目

# ASR 语音识别
POST   /api/projects/{id}/transcribe    # 开始语音识别
GET    /api/projects/{id}/transcribe    # 获取识别进度

# AI 分析
POST   /api/projects/{id}/analyze       # 开始 AI 分析（章节提取 + 可疑检测）
PUT    /api/projects/{id}/chapters      # 更新章节（用户编辑）

# 进度条生成
POST   /api/projects/{id}/generate-bar  # 生成进度条视频
GET    /api/projects/{id}/preview-bar   # 预览进度条（单帧截图）

# 视频合成与编辑
POST   /api/projects/{id}/compose       # 合成进度条到原视频
POST   /api/projects/{id}/trim          # 按章节删减视频
GET    /api/projects/{id}/download/{output_id}  # 下载产物

# AI 辅助
POST   /api/projects/{id}/polish        # 字幕润色
POST   /api/projects/{id}/notes         # 生成学习材料
POST   /api/projects/{id}/promo         # 生成推广素材

# 配置
GET    /api/settings                    # 获取配置
PUT    /api/settings                    # 更新配置
GET    /api/themes                      # 获取主题列表
```

### 5.2 工作流设计

```
Step 1: 输入
  ├── 上传视频 → 提取音频 → FunASR 识别 → 字幕
  └── 上传字幕 → 解析 → 字幕

Step 2: AI 分析 → 概述
  ├── 章节提取（语义分段）
  ├── 概述生成（每章节生成标题）
  ├── 输出到概述编辑器（独立文本框，格式：MM:SS 标题）
  └── 可疑段落检测（静音、空洞、重复）

Step 3: 概述编辑 → 应用
  ├── 用户在概述文本框中编辑章节（增删、改标题、调时间）
  ├── 点击"应用到进度条" → 实时预览进度条效果
  ├── 标记可疑段落的处理方式（保留/删除）
  └── 同时输出 B 站章节格式（可粘贴到简介）

Step 4: 输出
  ├── 生成透明进度条视频（MOV/MP4）
  ├── 自动合成到原视频（含章节元数据，PotPlayer 可识别）
  ├── 按章节删减视频（删除标记段落，重新编码）
  ├── 输出 B 站章节文本（MM:SS 标题 格式）
  └── 导出字幕 / 大纲 / 学习材料
```

---

## 六、视觉设计规范（高迪简约优雅风格）

### 6.0 设计原则

- **平面化**：无阴影、无渐变、无立体效果
- **简约**：留白充足，信息层次清晰
- **优雅**：细节精致，过渡平滑

### 6.1 色彩系统（莫兰迪色系）

| 用途 | 色值 | 说明 |
|------|------|------|
| 页面背景 | `#f5f4f0` | 暖灰白 |
| 卡片/标题栏 | `#fefefe` | 米白 |
| 边框 | `#e8e6e1` | 暖灰边框 |
| 主文字 | `#4a4a47` | 深灰棕 |
| 次文字 | `#6b6966` | 中灰棕 |
| 辅助文字 | `#9a9895` | 浅灰棕 |
| 主强调色 | `#7d9d9c` | 莫兰迪蓝绿 |
| 成功色 | `#8b9a7d` | 莫兰迪绿 |
| 错误色 | `#c4a7a7` | 莫兰迪粉红 |

### 6.2 字体与排版

```css
font-family: 'Microsoft YaHei', 'Noto Sans SC', sans-serif;
border-radius: 6px; /* 统一圆角 */
```

| 元素 | 字号 | 字重 |
|------|------|------|
| 标题 | 20px | 500 |
| 副标题 | 16px | 500 |
| 正文 | 14px | 400 |
| 辅助文字 | 12-13px | 400 |

### 6.3 品牌元素

**题头布局**（Header）：印章 + 产品名图片 + 副标题，水平排列

```
┌────────────────────────────────────────────────────────────┐
│ [高迪印章]  [高迪视频工具.png]  智能进度条 · 字幕 · 概述         │
└────────────────────────────────────────────────────────────┘
```

- **印章**: `web/public/images/高迪印章.png`（来源：`D:\Claudecode\共享资源\高迪印章.png`）
- **产品名图片**: `web/public/images/高迪视频工具.png`（来源：`D:\Claudecode\共享资源\高迪视频工具.png`）
- **副标题**: "智能进度条_字幕_概述" — 文字，14px，`#9a9895`（概述=语音→章节分析→标题生成→进度条）

**Header 代码参考**:
```tsx
<header style={{ display: "flex", alignItems: "center", padding: "10px 20px", gap: 15, borderBottom: "1px solid #e8e6e1", background: "#fefefe" }}>
  <img src="/images/高迪印章.png" alt="高迪" style={{ height: 40 }} />
  <img src="/images/高迪视频工具.png" alt="高迪视频工具" style={{ height: 40, objectFit: "contain" }} />
  <span style={{ fontSize: 14, color: "#9a9895" }}>智能进度条 · 字幕 · 概述</span>
</header>
```

### 6.4 禁止使用

- box-shadow（阴影）
- gradient（渐变）
- emoji 表情（使用 SVG 线图标替代）
- 过大圆角（>10px）
- 过渡动画超过 0.3s

---

## 七、前端页面设计

### 7.1 页面结构

```
/ (首页)
├── 项目列表 + 快速开始
│
/app/{projectId}
├── 工作台主页面
│   ├── 顶部：视频预览播放器（带实时进度条叠加）
│   ├── 中间：概述编辑器（独立文本框，可手动编辑章节/标题/时间）
│   │         AI 生成 → 用户编辑 → 应用到进度条
│   ├── 底部：视频工具条（播放/暂停、章节跳跃、保存视频、按章节删减）
│   └── 右侧：AI 分析面板（摘要、标签、可疑段落）
│
/app/{projectId}/generate
├── 进度条样式配置
│   ├── 主题选择
│   ├── 尺寸/圆角/动画设置
│   └── 实时预览
│
/app/{projectId}/export
├── 导出面板
│   ├── 进度条视频下载
│   ├── 合成视频下载
│   ├── 删减后视频下载
│   └── 字幕/大纲/学习材料下载
│
/settings
├── 系统设置
│   ├── AI 模型配置（DeepSeek / OpenAI / Ollama）
│   ├── ASR 引擎配置（FunASR / Whisper）
│   └── 输出偏好（默认格式、分辨率等）
```

---

## 八、与 vmarker 的关键差异

| 维度 | vmarker | 智能进度条 |
|------|---------|------------|
| 定位 | 视频标记工具集 | AI 视频助手 |
| ASR | OpenAI Whisper | FunASR（本地/远程） |
| AI 模型 | GPT-4o-mini | DeepSeek v4 Flash + Ollama |
| 认证 | Supabase | 无（本地工具） |
| 视频编辑 | 无 | 按章节删减、拆分 |
| 可疑检测 | 无 | 静音/空洞/重复检测 |
| 学习材料 | 无 | 笔记、思维导图、知识卡片 |
| 推广素材 | 无 | 标题、描述、标签 |
| 合成方式 | 需手动叠加 | 自动合成 + 手动叠加 |
| 架构复杂度 | SaaS 级（含认证、Docker） | 本地工具级（精简部署） |

---

## 九、开发阶段规划

### Phase 1: 基础框架 (MVP) — 进行中

- [x] 后端项目初始化（FastAPI + 数据模型）
- [x] 前端项目初始化（Next.js + 基础布局）
- [x] 字幕解析器（SRT/VTT/ASS）
- [x] FunASR 集成（音频提取 → 语音识别）
- [x] AI 章节提取（DeepSeek/OpenAI 兼容）
- [x] 基础进度条生成（MP4 视频，2fps，三行文字排版）
- [x] **按章节删减视频**（FFmpeg 精确裁剪 + 拼接）
- [x] 视频合成（进度条叠加 + 章节元数据嵌入，NVENC/libx264 自动回退）
- [x] 主题系统（10 种配色方案）
- [x] 视频播放器（带进度条叠加预览）
- [x] B 站章节格式导出
- [x] 一键启动脚本（start.bat）
- [ ] **防重复提交**（多次点击生成多个 ffmpeg 进程）
- [ ] **真实进度反馈**（当前为前端假进度，需 SSE/WebSocket）

### Phase 2: AI 能力

- [ ] 字幕润色
- [x] 可疑段落检测（静音检测为首要）
- [ ] 学习材料生成
- [ ] Ollama 本地模型集成
- [ ] 章节编辑器（拖拽调整时间）

### Phase 3: 视觉增强

- [x] 主题系统 + 高级样式定制
- [x] 自动合成到视频
- [x] 丰富视觉元素（三行标题排版、章节分隔线、进度指示线）
- [x] 视频预览播放器（实时叠加进度条）

### Phase 4: 扩展功能

- [ ] 视频推广素材生成
- [ ] 批量导出/拆分
- [ ] 知识卡片、思维导图输出
- [ ] CLI 命令行模式

---

## 十、约束与约定

### 10.1 技术约束

- Python >=3.13，uv 管理依赖
- 所有文件 UTF-8 编码
- FFmpeg 必须在系统 PATH 中
- FunASR 需要独立部署（Docker 或本地服务）

### 10.2 代码规范

- Python: Ruff 格式化，类型注解全覆盖
- 每文件不超过 500 行
- 函数不超过 30 行
- API 端点统一错误格式

### 10.3 目录结构（实际）

```
智能进度条/
├── backend/
│   ├── src/smartbar/
│   │   ├── api/
│   │   │   ├── __init__.py  # FastAPI app + CORS + 路由挂载
│   │   │   └── routes.py    # 所有 API 端点
│   │   ├── __init__.py
│   │   ├── ai.py            # AI 文本模型集成
│   │   ├── asr.py           # ASR 引擎集成
│   │   ├── bar.py           # 进度条帧渲染
│   │   ├── chapters.py      # 章节提取与验证
│   │   ├── composer.py      # 视频合成
│   │   ├── config.py        # 全局配置
│   │   ├── encoder.py       # FFmpeg 视频编码器
│   │   ├── models.py        # Pydantic 数据模型
│   │   ├── parser.py        # 字幕解析（SRT/VTT/ASS）
│   │   ├── themes.py        # 主题配色
│   │   └── trimmer.py       # 视频裁剪
│   └── pyproject.toml
├── web/
│   ├── src/
│   │   ├── app/
│   │   │   ├── page.tsx            # 首页（主工作台）
│   │   │   ├── layout.tsx          # 全局布局
│   │   │   ├── globals.css         # 全局样式
│   │   │   ├── app/[projectId]/    # 项目详情页
│   │   │   └── settings/           # 设置页
│   │   ├── components/
│   │   │   ├── Header.tsx
│   │   │   ├── Footer.tsx
│   │   │   ├── OverviewEditor.tsx  # 章节概述编辑器
│   │   │   └── VideoToolbar.tsx    # 视频工具条
│   │   └── lib/
│   │       └── api.ts              # API 客户端
│   └── package.json
├── start.bat                # 一键启动脚本
├── TASK.md                  # 本文件
├── CLAUDE.md                # 项目配置
└── CHANGELOG.md             # 工作日志
```

---

## 十一、待确认事项

1. ~~**FunASR 部署方式** — Docker 容器还是 Python 包集成？~~ → 已选：Python 包集成（`asr_server.py`）
2. ~~**Ollama 支持** — 是否在 MVP 阶段就集成？~~ → Phase 2
3. ~~**项目存储** — 文件系统还是 SQLite？~~ → 已选：文件系统（JSON 文件）
4. ~~**前端状态管理** — RSC 还是客户端？~~ → 已选：客户端 useState + LocalStorage 持久化
5. **实时进度** — ASR 和视频生成是长时间任务，用 WebSocket 还是 SSE 推送进度？→ 待定，当前用前端假进度条
