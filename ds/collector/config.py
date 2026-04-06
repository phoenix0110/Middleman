import os
from pathlib import Path

from dotenv import load_dotenv

DS_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(DS_ROOT / ".env")


DATABASE_PATH: Path = DS_ROOT / os.getenv("DATABASE_PATH", "data/xianyu.db")
STATE_DIR: Path = DS_ROOT / os.getenv("STATE_DIR", "state")
HEADLESS: bool = os.getenv("HEADLESS", "true").lower() in ("true", "1", "yes")
DELAY_MIN: int = int(os.getenv("DELAY_MIN", "3"))
DELAY_MAX: int = int(os.getenv("DELAY_MAX", "8"))

XHS_MCP_URL: str = os.getenv("XHS_MCP_URL", "http://localhost:18060/mcp")
