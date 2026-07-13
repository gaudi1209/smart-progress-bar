const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8601";

export interface ProjectInfo {
  id: string;
  source_type: string;
  source_name: string;
  duration: number;
  status: string;
  created_at: string;
}

export interface ChapterData {
  title: string;
  start_time: number;
  end_time: number;
  summary: string;
  action: string;
}

async function apiFetch(path: string, options?: RequestInit) {
  const url = `${API_BASE}${path}`;
  const res = await fetch(url, options);
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API Error ${res.status}: ${text}`);
  }
  return res;
}

export const api = {
  async createProject(file: File): Promise<ProjectInfo> {
    const form = new FormData();
    form.append("file", file);
    const res = await apiFetch("/api/projects", { method: "POST", body: form });
    return res.json();
  },

  async getProject(pid: string): Promise<ProjectInfo> {
    const res = await apiFetch(`/api/projects/${pid}`);
    return res.json();
  },

  async deleteProject(pid: string) {
    await apiFetch(`/api/projects/${pid}`, { method: "DELETE" });
  },

  async analyzeProject(pid: string, mode = "ai", interval = 60) {
    const res = await apiFetch(`/api/projects/${pid}/analyze?mode=${mode}&interval=${interval}`, { method: "POST" });
    return res.json();
  },

  async summary(pid: string) {
    const res = await apiFetch(`/api/projects/${pid}/summary`, { method: "POST" });
    return res.json();
  },

  async updateChapters(pid: string, overview: { chapters: ChapterData[]; duration: number }) {
    const res = await apiFetch(`/api/projects/${pid}/chapters`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(overview),
    });
    return res.json();
  },

  async generateBar(pid: string, options: { theme?: string; format?: string; width?: number; height?: number } = {}) {
    const params = new URLSearchParams();
    if (options.theme) params.set("theme", options.theme);
    if (options.format) params.set("format", options.format);
    if (options.width) params.set("width", String(options.width));
    if (options.height) params.set("height", String(options.height));
    const res = await apiFetch(`/api/projects/${pid}/generate-bar?${params}`, { method: "POST" });
    return res.json();
  },

  getPreviewUrl(pid: string, theme = "morandi-teal", progress = 0.42) {
    return `${API_BASE}/api/projects/${pid}/preview-bar?theme=${theme}&progress=${progress}`;
  },

  async compose(pid: string, theme = "morandi-teal", position = "top", burnSubtitles = true) {
    const res = await apiFetch(`/api/projects/${pid}/compose?theme=${theme}&position=${position}&burn_subtitles=${burnSubtitles}`, { method: "POST" });
    return res.json();
  },

  async trim(pid: string) {
    const res = await apiFetch(`/api/projects/${pid}/trim`, { method: "POST" });
    return res.json();
  },

  async uploadBar(pid: string, file: File) {
    const form = new FormData();
    form.append("file", file);
    const res = await apiFetch(`/api/projects/${pid}/upload-bar`, { method: "POST", body: form });
    return res.json();
  },

  async uploadSubtitles(pid: string, subtitles: any[]) {
    const res = await apiFetch(`/api/projects/${pid}/upload-subtitles`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ subtitles }),
    });
    return res.json();
  },

  async transcribe(pid: string) {
    const res = await apiFetch(`/api/projects/${pid}/transcribe`, { method: "POST" });
    return res.json();
  },

  async getBilibili(pid: string): Promise<string> {
    const res = await apiFetch(`/api/bilibili/${pid}`);
    return res.text();
  },

  getDownloadUrl(pid: string, filename: string) {
    return `${API_BASE}/api/projects/${pid}/download/${filename}`;
  },

  async getThemes() {
    const res = await apiFetch("/api/themes");
    return res.json();
  },

  async getSettings() {
    const res = await apiFetch("/api/settings");
    return res.json();
  },

  async updateSettings(settings: Record<string, unknown>) {
    const res = await apiFetch("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(settings),
    });
    return res.json();
  },
};
