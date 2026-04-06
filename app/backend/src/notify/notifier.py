import logging

import httpx

from ..config import settings

logger = logging.getLogger(__name__)


async def notify(title: str, message: str, url: str = ""):
    """Fan out notification to all configured channels."""
    sent = False

    if settings.ntfy_topic_url:
        sent |= await _send_ntfy(title, message, url)

    if settings.bark_url:
        sent |= await _send_bark(title, message, url)

    if settings.telegram_bot_token and settings.telegram_chat_id:
        sent |= await _send_telegram(title, message, url)

    if not sent:
        logger.warning("No notification channel configured; message dropped: %s", title)

    return sent


async def _send_ntfy(title: str, message: str, url: str) -> bool:
    try:
        headers = {"Title": title}
        if url:
            headers["Click"] = url
        async with httpx.AsyncClient() as client:
            resp = await client.post(settings.ntfy_topic_url, content=message, headers=headers)
            return resp.status_code == 200
    except Exception as e:
        logger.error("ntfy send failed: %s", e)
        return False


async def _send_bark(title: str, message: str, url: str) -> bool:
    try:
        bark_url = settings.bark_url.rstrip("/")
        api_url = f"{bark_url}/{title}/{message}"
        if url:
            api_url += f"?url={url}"
        async with httpx.AsyncClient() as client:
            resp = await client.get(api_url)
            return resp.status_code == 200
    except Exception as e:
        logger.error("Bark send failed: %s", e)
        return False


async def _send_telegram(title: str, message: str, url: str) -> bool:
    try:
        text = f"*{title}*\n{message}"
        if url:
            text += f"\n[View]({url})"
        api_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
        async with httpx.AsyncClient() as client:
            resp = await client.post(api_url, json={
                "chat_id": settings.telegram_chat_id,
                "text": text,
                "parse_mode": "Markdown",
            })
            return resp.status_code == 200
    except Exception as e:
        logger.error("Telegram send failed: %s", e)
        return False
