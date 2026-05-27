import os
from pathlib import Path

from .models import AppConfig, AIProviderConfig, ASRConfig

_project_root = Path(__file__).resolve().parent.parent.parent
_env_file = _project_root / ".env"


def _load_dotenv() -> None:
    if not _env_file.exists():
        return
    with open(_env_file, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key, value = key.strip(), value.strip()
            if key and key not in os.environ:
                os.environ[key] = value


def get_settings() -> AppConfig:
    _load_dotenv()
    saved_path = _project_root / "data" / "settings.json"
    if saved_path.exists():
        import json
        with open(saved_path, encoding="utf-8") as f:
            return AppConfig(**json.load(f))
    return AppConfig(
        ai=AIProviderConfig(
            api_base=os.getenv("API_BASE", "https://api.deepseek.com"),
            api_key=os.getenv("API_KEY", ""),
            model=os.getenv("API_MODEL", "deepseek-v4-flash"),
        ),
        asr=ASRConfig(
            engine=os.getenv("ASR_ENGINE", "funasr"),
            server_url=os.getenv("ASR_SERVER_URL", "http://localhost:10095"),
        ),
    )


def get_projects_dir() -> Path:
    d = _project_root / "data" / "projects"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_outputs_dir() -> Path:
    d = _project_root / "data" / "outputs"
    d.mkdir(parents=True, exist_ok=True)
    return d
