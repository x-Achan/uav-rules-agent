"""运行配置。

配置来自项目根目录 .env，缺失键从环境变量兜底。
密钥只留在服务端，绝不下发前端、不写日志。
"""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
SESSION_DIR = DATA_DIR / "sessions"
CLAUSE_DIR = DATA_DIR / "clauses"
WEB_DIR = ROOT / "web"
DB_PATH = DATA_DIR / "lowrule.db"


def _load_dotenv() -> None:
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        # 不覆盖已经显式导出的环境变量
        os.environ.setdefault(key, value)


_load_dotenv()

API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")
TEMPERATURE = float(os.environ.get("TEMPERATURE", "0.2"))
MAX_TURNS = int(os.environ.get("MAX_TURNS", "24"))

for _d in (DATA_DIR, SESSION_DIR, CLAUSE_DIR):
    _d.mkdir(parents=True, exist_ok=True)
