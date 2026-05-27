"use client";

import { useState, useEffect } from "react";
import { api } from "@/lib/api";
import Link from "next/link";

export default function SettingsPage() {
  const [settings, setSettings] = useState({
    ai: { api_base: "https://api.deepseek.com", api_key: "", model: "deepseek-v4-flash" },
    asr: { engine: "funasr", server_url: "http://localhost:10095" },
    ollama: { api_base: "http://localhost:11434/v1", api_key: "ollama", model: "qwen3" },
  });
  const [saved, setSaved] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState("");

  useEffect(() => {
    api.getSettings().then(setSettings).catch(console.error);
  }, []);

  async function handleSave() {
    try {
      await api.updateSettings(settings);
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } catch (e) {
      alert("保存失败: " + (e as Error).message);
    }
  }

  async function handleTest() {
    setTesting(true);
    setTestResult("");
    try {
      const res = await fetch(`${settings.ai.api_base}/v1/models`, {
        headers: { Authorization: `Bearer ${settings.ai.api_key}` },
      });
      setTestResult(res.ok ? "连接成功" : `连接失败: HTTP ${res.status}`);
    } catch (e) {
      setTestResult("连接失败: " + (e as Error).message);
    } finally {
      setTesting(false);
    }
  }

  return (
    <div style={{ maxWidth: 700, margin: "30px auto", padding: "0 20px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 24 }}>
        <h1 style={{ fontSize: 20, fontWeight: 500, color: "#4a4a47" }}>系统设置</h1>
        <Link href="/" className="btn btn-outline" style={{ textDecoration: "none", fontSize: 13, padding: "6px 14px" }}>
          返回首页
        </Link>
      </div>

      {/* AI 模型配置 */}
      <div className="card">
        <h2 style={{ fontSize: 16, fontWeight: 500, color: "#4a4a47", marginBottom: 16 }}>AI 模型配置</h2>
        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <label style={{ fontSize: 13, color: "#6b6966" }}>
            API Base URL
            <input
              type="text"
              value={settings.ai.api_base}
              onChange={(e) => setSettings({ ...settings, ai: { ...settings.ai, api_base: e.target.value } })}
              style={{ width: "100%", marginTop: 4 }}
              placeholder="https://api.deepseek.com"
            />
          </label>
          <label style={{ fontSize: 13, color: "#6b6966" }}>
            API Key
            <input
              type="password"
              value={settings.ai.api_key}
              onChange={(e) => setSettings({ ...settings, ai: { ...settings.ai, api_key: e.target.value } })}
              style={{ width: "100%", marginTop: 4 }}
              placeholder="sk-..."
            />
          </label>
          <label style={{ fontSize: 13, color: "#6b6966" }}>
            模型名称
            <input
              type="text"
              value={settings.ai.model}
              onChange={(e) => setSettings({ ...settings, ai: { ...settings.ai, model: e.target.value } })}
              style={{ width: "100%", marginTop: 4 }}
              placeholder="deepseek-v4-flash"
            />
          </label>
          <button className="btn btn-outline" style={{ fontSize: 13, padding: "8px 14px", alignSelf: "flex-start" }} onClick={handleTest} disabled={testing}>
            {testing ? "测试中..." : "测试连接"}
          </button>
          {testResult && <p style={{ fontSize: 13, color: testResult.includes("成功") ? "#8b9a7d" : "#c4a7a7" }}>{testResult}</p>}
        </div>
      </div>

      {/* ASR 引擎配置 */}
      <div className="card">
        <h2 style={{ fontSize: 16, fontWeight: 500, color: "#4a4a47", marginBottom: 16 }}>语音识别 (ASR)</h2>
        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <label style={{ fontSize: 13, color: "#6b6966" }}>
            引擎类型
            <select
              value={settings.asr.engine}
              onChange={(e) => setSettings({ ...settings, asr: { ...settings.asr, engine: e.target.value } })}
              style={{ width: "100%", marginTop: 4 }}
            >
              <option value="funasr">FunASR（阿里）</option>
              <option value="whisper">Whisper (OpenAI)</option>
            </select>
          </label>
          <label style={{ fontSize: 13, color: "#6b6966" }}>
            服务地址
            <input
              type="text"
              value={settings.asr.server_url}
              onChange={(e) => setSettings({ ...settings, asr: { ...settings.asr, server_url: e.target.value } })}
              style={{ width: "100%", marginTop: 4 }}
              placeholder="http://localhost:10095"
            />
          </label>
        </div>
      </div>

      {/* Ollama 本地模型 */}
      <div className="card">
        <h2 style={{ fontSize: 16, fontWeight: 500, color: "#4a4a47", marginBottom: 16 }}>Ollama 本地模型</h2>
        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <label style={{ fontSize: 13, color: "#6b6966" }}>
            API Base URL
            <input
              type="text"
              value={settings.ollama.api_base}
              onChange={(e) => setSettings({ ...settings, ollama: { ...settings.ollama, api_base: e.target.value } })}
              style={{ width: "100%", marginTop: 4 }}
              placeholder="http://localhost:11434/v1"
            />
          </label>
          <label style={{ fontSize: 13, color: "#6b6966" }}>
            模型名称
            <input
              type="text"
              value={settings.ollama.model}
              onChange={(e) => setSettings({ ...settings, ollama: { ...settings.ollama, model: e.target.value } })}
              style={{ width: "100%", marginTop: 4 }}
              placeholder="qwen3"
            />
          </label>
        </div>
      </div>

      {/* 保存按钮 */}
      <div style={{ textAlign: "center", marginTop: 20 }}>
        <button className="btn btn-primary" onClick={handleSave} style={{ padding: "12px 40px" }}>
          {saved ? "已保存" : "保存设置"}
        </button>
      </div>
    </div>
  );
}
