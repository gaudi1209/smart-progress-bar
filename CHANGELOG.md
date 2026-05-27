# 智能进度条 — 工作日志

## 2026-05-27 项目启动 + MVP 首次调试

### 完成事项

1. **后端搭建**（FastAPI + Python 3.14）
   - 项目管理：上传视频/字幕、查询、删除
   - ASR 语音识别：FunASR 集成，音频提取
   - AI 章节分析：DeepSeek API，自动提取章节标题
   - 字幕解析：SRT/VTT/ASS 格式
   - 进度条生成：Pillow 渲染帧 → FFmpeg 编码为 MP4
   - 视频合成：进度条叠加到原视频 + 章节元数据嵌入
   - 视频裁剪：按章节保留/删除段落
   - 主题系统：10 种配色方案

2. **前端搭建**（Next.js + TypeScript）
   - 单页主界面：上传 → 编辑 → 生成 → 下载
   - 字幕编辑器（SRT 格式，支持拖拽载入）
   - 章节概述编辑器（MM:SS 标题格式）
   - 视频播放器（带进度条叠加预览）
   - 视频工具条（章节跳跃、保存、删减）
   - LocalStorage 状态持久化
   - 系统设置页面（AI/ASR 配置）

3. **启动脚本** — `start.bat` 一键启动（清 pycache + 后端 + 前端）

### Bug 修复记录

#### Bug 1: 合成视频 CORS 错误 + 500 Internal Server Error
- **现象**: 前端调用 `/compose` 端点时，CORS 阻断 + 后端 500
- **根因**:
  - `composer.py` 使用 `-hwaccel cuda` + `h264_nvenc`，无 NVIDIA GPU 时 ffmpeg 直接崩溃
  - 崩溃时 CORS header 未附加
- **修复**: NVENC 失败自动回退 libx264；compose 端点添加 try/catch 返回 JSON 错误

#### Bug 2: 前端 `timer is not defined` ReferenceError
- **现象**: page.tsx:298 报 ReferenceError
- **根因**: `const timer = setInterval(...)` 声明在 `try` 块内，`finally` 块访问不到
- **修复**: `let timer` 提到 try 之前，finally 中加 `if (timer)` 保护

#### Bug 3: 进度条视频损坏（moov atom not found）
- **现象**: 生成的 bar.mp4 无法播放，ffprobe 报 moov atom not found
- **根因**: 三个问题叠加
  - 1) 默认 30fps，57 分钟视频 = 103,492 帧 × 460KB/帧 ≈ 48GB 管道数据，ffmpeg 处理不完
  - 2) `stderr=subprocess.PIPE` 导致管道死锁（stderr 缓冲区满 → ffmpeg 阻塞 → stdin 写入阻塞）
  - 3) MP4 输出缺少 `-movflags +faststart`（moov atom 在文件末尾，写入中断时丢失）
- **修复**:
  - 默认 FPS 从 30 降到 2（进度条移动极慢，2fps 足够）
  - stderr 改为临时文件，避免管道死锁
  - 添加 `-movflags +faststart`
- **经验**: pyc 缓存（`__pycache__`）会导致代码修改不生效，必须清理后重启

#### Bug 4: 进度条文字排版问题
- **现象**: 文字顶着上下边缘，中间空一大截；标题被截断显示不全
- **根因**: 字号计算不合理（h//7=8px, h//5=12px），定位用固定 pad=4
- **修复**: 三行布局（每格分上中下三行），标题从顶行往下排，逐字符换行，字号 = 行高 × 0.6

#### Bug 5: 下载失败（Windows COM 错误）
- **现象**: `showSaveFilePicker` 报 "state cached in interface object" 错误
- **根因**: 中文文件名导致 Windows COM 接口编码问题
- **修复**: 统一用 `downloadBlob()` 函数，`showSaveFilePicker` 失败自动回退到 `<a>` 下载

#### Bug 6: start.bat 编码问题
- **现象**: bat 文件含中文，cmd.exe 按 GBK 解析乱码，命令全部失败
- **修复**: bat 文件改为纯 ASCII，文件名用英文 `start.bat`

### 技术决策

| 决策 | 选项 | 选择 | 理由 |
|------|------|------|------|
| 进度条 FPS | 30 / 2 | 2 | 进度指示线移动极慢，2fps 足够；30fps 会导致长视频管道数据爆炸 |
| 合成编码 | NVENC only / NVENC+libx264 fallback | 后者 | 用户可能无 NVIDIA GPU |
| 文件下载 | showSaveFilePicker / 传统 a.download | 先尝试前者，失败回退后者 | 中文文件名导致 COM 错误 |
| bar 视频高度 | 60px / 90px | 90px | 需要三行文字排版空间 |
| bat 编码 | UTF-8 / ASCII | ASCII | cmd.exe 不支持 UTF-8 bat |

### 待改进

- [ ] 进度条预览与实际生成尺寸不一致（预览可能还在用旧尺寸）
- [ ] 长视频合成速度优化（57 分钟视频合成耗时较长）
- [ ] 前端进度条假进度需改为真实进度反馈（SSE/WebSocket）
- [ ] 多次点击按钮会启动多个 ffmpeg 进程，需要防重复提交
- [ ] 视频工具条的"保存视频"和"按章节删减"按钮缺少 loading 状态
