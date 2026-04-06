from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # AI
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model_name: str = "gpt-4o"

    # Xianyu
    xianyu_cookies_str: str = ""

    # Notifications
    ntfy_topic_url: str = ""
    bark_url: str = ""
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    # Server
    server_host: str = "0.0.0.0"
    server_port: int = 8000

    # Scraper
    run_headless: bool = True
    scrape_delay_min: int = 3
    scrape_delay_max: int = 8

    # Database
    database_path: str = "app/data/middleman.sqlite3"

    @property
    def database_url(self) -> str:
        return f"sqlite+aiosqlite:///{self.database_path}"

    @property
    def database_url_sync(self) -> str:
        return f"sqlite:///{self.database_path}"

    @property
    def state_dir(self) -> Path:
        return Path("app/state")

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
