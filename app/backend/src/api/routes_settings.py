from fastapi import APIRouter

from ..config import settings

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("/")
async def get_settings():
    return {
        "openai_base_url": settings.openai_base_url,
        "openai_model_name": settings.openai_model_name,
        "has_api_key": bool(settings.openai_api_key),
        "run_headless": settings.run_headless,
        "scrape_delay_min": settings.scrape_delay_min,
        "scrape_delay_max": settings.scrape_delay_max,
        "notifications": {
            "ntfy_configured": bool(settings.ntfy_topic_url),
            "bark_configured": bool(settings.bark_url),
            "telegram_configured": bool(settings.telegram_bot_token and settings.telegram_chat_id),
        },
    }
