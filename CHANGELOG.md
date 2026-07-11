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

---

## 2026-07-11 功能完善 + 关键 Bug 修复

### 完成事项

1. **start.bat 完善** — 加入 FunASR ASR 服务器（端口 10095）启动
2. **载入进度条功能** — 支持上传已有 bar.mp4 与当前视频合成（前端按钮 + 后端 `/upload-bar` 端点）
3. **字幕精确对齐** — FunASR 长音频时间戳漂移问题修复
4. **AI 章节分析优化** — 前密后疏问题修复 + 标题凝练

### Bug 修复记录

#### Bug 7: 微信占用端口 8600，前端无法启动
- **现象**: 8600 端口被 Weixin.exe 占用，next dev 启动失败
- **根因**: 微信后台进程随机占用端口
- **修复**: 前端端口从 8600 改为 8700

#### Bug 8: transcribe 端点 CORS 错误（FunASR 未启动）
- **现象**: 调用 transcribe 时浏览器报 CORS 阻断
- **根因**: FunASR 服务器未启动，httpx 连接被拒，异常向上抛导致后端返回错误响应时 CORS header 丢失
- **修复**: start.bat 增加 ASR 服务器启动；transcribe 路由添加 try/except 返回 502 + 明确错误提示

#### Bug 9: 合成视频进度条占满整个画面
- **现象**: 合成后进度条被拉伸到整个画面高度
- **根因**: `scale2ref=iw:ih` 的 `iw`/`ih` 指被缩放流自身尺寸，等于没缩放
- **修复**: 改用 ffprobe 先探测视频宽度，`[1:v]scale={video_w}:90[bar]` 显式数值缩放 + vstack

#### Bug 10: 合成 filter `[0:v][v]` 裸重命名无效
- **现象**: compose 反复失败，composed.mp4 时间戳停留在旧版本
- **根因**: ffmpeg filter_complex 里 `[0:v][v]` 这种不带 filter 的"裸重命名"语法无效，导致整个 filtergraph 报错
- **修复**: 直接在 vstack 里用 `[0:v]`，filter 改为 `[1:v]scale=W:90[bar];[bar][0:v]vstack=inputs=2`

#### Bug 11: 字幕时间戳与视频对不上（严重漂移）
- **现象**: 字幕该在 1:46:55 出现，实际显示在 1:52:40（后移 345 秒）；末尾几条全部塌缩到 7274 秒
- **根因**: FunASR paraformer-zh + fsmn-vad 处理 2 小时长音频时，VAD 时间戳累积漂移；`sentence_info` 后段被赋值为音频末尾时间
- **修复**: 客户端按静音点切分音频（每 5 分钟一块，在 ±60s 窗口找最近静音中点），逐块识别后按块起始时间偏移累加——把漂移限制在单块内
- **子 Bug**: `_detect_silences` 用 `text=True` 解码 ffmpeg stderr 返回 None（Windows 中文环境编码问题）→ 改为字节捕获 + `decode("utf-8", errors="replace")`

#### Bug 12: AI 章节前密后疏
- **现象**: AI 分析出的章节开头密集、后半稀疏
- **根因**: `extract_ai` 直接截断字幕前 15000 字符——2 小时视频全文约 5 万字，AI 只看到前 25-30% 内容，后半部分瞎猜
- **修复**: 改为按时间窗口均匀采样（每 5 分钟一窗，上限 24 窗，每窗取最长代表句），AI 看到整条视频全貌

#### Bug 13: 章节标题过长放不下
- **现象**: 进度条格子窄，长标题被截断
- **修复**: prompt 明确要求标题 ≤ 8 字，给出凝练示例；章节数改为 8-16（按语义转折）

### 关键技术决策

| 决策 | 选择 | 理由 |
|------|------|------|
| 前端端口 | 8600 → 8700 | 微信占用 8600 |
| ASR 启动 | start.bat 集成 | 避免漏启动导致 transcribe 崩 |
| 合成方式 | vstack（视频+bar 垂直堆叠） | 不遮挡原视频，画面高度 +90px |
| bar 缩放 | ffprobe 探测 + 显式 scale | 避免 scale2ref 变量歧义 |
| 长音频对齐 | 静音点切块逐块识别 | 限制 VAD 漂移在 5 分钟内 |
| ffmpeg stderr | 字节 + UTF-8 replace | Windows 中文环境 text=True 失败 |
| AI 采样 | 24 窗均匀采样 + 最长代表句 | 避免截断导致前密后疏 |

### 待改进

- [ ] 静音切块的边界句子可能被切成两半（需加 overlap 去重）
- [ ] AI 章节标题长度仅靠 prompt 约束，无后处理强校验
- [ ] 合成视频仍是假进度条（90% 卡住等后端）

