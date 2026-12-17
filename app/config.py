import os
from pathlib import Path


def _load_dotenv() -> None:
    env = Path(".env")
    if env.exists():
        for line in env.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


_load_dotenv()


def api_key() -> str:
    return os.environ.get("ANTHROPIC_API_KEY", "").strip()


def model() -> str:
    return os.environ.get("CV_MODEL", "claude-sonnet-5-5")


def data_dir() -> Path:
    p = Path(os.environ.get("CV_DATA_DIR", "./data"))
    p.mkdir(parents=True, exist_ok=True)
    return p


def paid_tier() -> bool:
    return os.environ.get("CV_PAID_TIER", "0") == "1"
