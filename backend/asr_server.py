"""FunASR OpenAI-compatible ASR server.

Provides POST /v1/audio/transcriptions endpoint on port 10095.
Usage: python asr_server.py
"""

import re
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

app = FastAPI(title="FunASR Server")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

model = None

# 句末标点，用于将词级 timestamp 聚合成句子
_SENT_END = re.compile(r"[。！？；\n]")


def get_model():
    global model
    if model is None:
        from funasr import AutoModel
        print("Loading paraformer-zh model...")
        model = AutoModel(
            model="paraformer-zh",
            model_revision="v2.0.4",
            vad_model="fsmn-vad",
            vad_model_revision="v2.0.4",
            punc_model="ct-punc",
            punc_model_revision="v2.0.4",
        )
        print("Model loaded.")
    return model


_PUNC = set("。，、！？；：""''…—·,.")


def _group_by_sentence(text, timestamps):
    """将 text（含标点）和 [start_ms, end_ms] 配对，按句子聚合。

    timestamps 数量少于 text（标点恢复不产生时间戳），
    标点沿用前一个字符的时间戳。
    """
    segments = []
    buf_start = None
    buf_end = None
    buf_chars = []
    ts_idx = 0

    for char in text:
        if ts_idx < len(timestamps) and char not in _PUNC:
            ts = timestamps[ts_idx]
            ts_idx += 1
        # else: 标点或超出范围，沿用上一个 ts

        if buf_start is None and ts_idx <= len(timestamps):
            buf_start = timestamps[ts_idx - 1][0] if ts_idx > 0 else 0
            buf_end = timestamps[ts_idx - 1][1] if ts_idx > 0 else 0
        if ts_idx > 0 and ts_idx <= len(timestamps):
            buf_end = timestamps[ts_idx - 1][1]

        buf_chars.append(char)
        if _SENT_END.search(char):
            segments.append({
                "start": buf_start / 1000 if buf_start else 0,
                "end": buf_end / 1000 if buf_end else 0,
                "text": "".join(buf_chars),
            })
            buf_start = None
            buf_end = None
            buf_chars = []

    if buf_chars:
        segments.append({
            "start": (buf_start or 0) / 1000,
            "end": (buf_end or (timestamps[-1][1] if timestamps else 0)) / 1000,
            "text": "".join(buf_chars),
        })
    return segments


@app.post("/v1/audio/transcriptions")
async def transcribe(file: UploadFile = File(...), model_name: str = "paraformer-zh", language: str = "zh"):
    with tempfile.NamedTemporaryFile(suffix=Path(file.filename or "audio.wav").suffix, delete=False) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        m = get_model()
        # 在线程池中跑模型推理，不阻塞事件循环 → 支持并发请求
        from starlette.concurrency import run_in_threadpool
        result = await run_in_threadpool(m.generate, input=tmp_path, batch_size_s=300)
        res = result[0] if result else {}
        full_text = res.get("text", "")

        if "sentence_info" in res:
            segments = [
                {"start": s.get("start", 0) / 1000, "end": s.get("end", 0) / 1000, "text": s.get("text", "")}
                for s in res["sentence_info"]
            ]
        elif "timestamp" in res:
            segments = _group_by_sentence(full_text, res["timestamp"])
        else:
            return {"text": full_text, "segments": []}

        return {"text": full_text, "segments": segments}
    finally:
        Path(tmp_path).unlink(missing_ok=True)


if __name__ == "__main__":
    print("Starting FunASR server on port 10095...")
    print("First request will download and load the model (may take a few minutes).")
    uvicorn.run(app, host="0.0.0.0", port=10095)
