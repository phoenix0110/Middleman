import json
from pathlib import Path

from ..config import settings


def load_cookies(account_name: str = "default") -> list[dict]:
    cookie_file = settings.state_dir / f"{account_name}.json"
    if not cookie_file.exists():
        return []

    with open(cookie_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    if isinstance(data, list):
        return data
    if isinstance(data, dict) and "cookies" in data:
        return data["cookies"]
    return []


def save_cookies(cookies: list[dict], account_name: str = "default"):
    settings.state_dir.mkdir(parents=True, exist_ok=True)
    cookie_file = settings.state_dir / f"{account_name}.json"

    with open(cookie_file, "w", encoding="utf-8") as f:
        json.dump(cookies, f, ensure_ascii=False, indent=2)


def parse_cookie_string(cookie_str: str) -> list[dict]:
    """Parse a raw cookie header string into Playwright-compatible cookie dicts."""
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


def list_accounts() -> list[str]:
    if not settings.state_dir.exists():
        return []
    return [f.stem for f in settings.state_dir.glob("*.json")]
