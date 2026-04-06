import json
from pathlib import Path

from . import config


def parse_cookie_string(cookie_str: str) -> list[dict]:
    """Parse a raw Cookie header string into Playwright-compatible dicts."""
    cookies = []
    for pair in cookie_str.split(";"):
        pair = pair.strip()
        if "=" not in pair:
            continue
        name, value = pair.split("=", 1)
        cookies.append({
            "name": name.strip(),
            "value": value.strip(),
            "domain": ".goofish.com",
            "path": "/",
        })
    return cookies


def load_cookies(account_name: str = "default") -> list[dict]:
    path = config.STATE_DIR / f"{account_name}.json"
    if not path.exists():
        return []

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if isinstance(data, list):
        return data
    if isinstance(data, dict) and "cookies" in data:
        return data["cookies"]
    return []


def save_cookies(cookies: list[dict], account_name: str = "default"):
    config.STATE_DIR.mkdir(parents=True, exist_ok=True)
    path = config.STATE_DIR / f"{account_name}.json"

    with open(path, "w", encoding="utf-8") as f:
        json.dump(cookies, f, ensure_ascii=False, indent=2)


def load_cookies_from_file(file_path: str) -> list[dict]:
    """Load cookies from an exported JSON file (Chrome extension or EditThisCookie format)."""
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if isinstance(data, list):
        return data
    if isinstance(data, dict) and "cookies" in data:
        return data["cookies"]
    return []


def list_accounts() -> list[str]:
    if not config.STATE_DIR.exists():
        return []
    return sorted(f.stem for f in config.STATE_DIR.glob("*.json"))
