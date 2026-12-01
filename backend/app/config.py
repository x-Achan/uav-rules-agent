"""运行配置。

配置来自仓库根目录 .env，缺失键从环境变量兜底。
密钥只留在服务端，绝不下发前端、不写日志。

目录约定（前后端分离）：
  <repo>/backend/app/config.py  ->  BACKEND_ROOT=<repo>/backend，ROOT=<repo>
  <repo>/frontend               ->  前端静态页（由本服务托管）
  <repo>/低空规则                ->  文件库（只读，不作任何改写）
  <repo>/data                   ->  运行时数据（可删可重建）
"""

from __future__ import annotations

import os
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent.parent   # backend/
ROOT = BACKEND_ROOT.parent                              # 仓库根
DATA_DIR = ROOT / "data"
SESSION_DIR = DATA_DIR / "sessions"
CLAUSE_DIR = DATA_DIR / "clauses"
WEB_DIR = ROOT / "frontend"                             # 前端构建产物/静态页
CORPUS_DIR = ROOT / "低空规则"                            # 文件库（只读）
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
