"""Xianyu WebSocket messaging client.

Connects to Xianyu's messaging system using cookies for auth,
receives buyer messages, and dispatches AI replies.

Based on patterns from XianyuAutoAgent.
"""

import asyncio
import json
import logging
import time

import websockets

from ..config import settings
from ..scraper.cookies import load_cookies

logger = logging.getLogger(__name__)

XIANYU_WS_URL = "wss://wss-goofish.alibaba.com/"


class XianyuWSClient:
    def __init__(self, account_name: str = "default", on_message=None):
        self.account_name = account_name
        self.on_message = on_message
        self._ws = None
        self._running = False

    def _build_cookie_header(self) -> str:
        cookies = load_cookies(self.account_name)
        return "; ".join(f"{c['name']}={c['value']}" for c in cookies)

    async def connect(self):
        cookie_header = self._build_cookie_header()
        if not cookie_header:
            logger.error("No cookies available for account %s", self.account_name)
            return

        headers = {
            "Cookie": cookie_header,
            "Origin": "https://www.goofish.com",
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
        }

        try:
            self._ws = await websockets.connect(XIANYU_WS_URL, extra_headers=headers)
            self._running = True
            logger.info("Connected to Xianyu WebSocket")
        except Exception as e:
            logger.error("WebSocket connection failed: %s", e)
            raise

    async def listen(self):
        if not self._ws:
            await self.connect()

        while self._running:
            try:
                raw = await self._ws.recv()
                data = json.loads(raw) if isinstance(raw, str) else raw

                msg_type = data.get("type", "")
                if msg_type in ("message", "chat"):
                    await self._handle_message(data)
                elif msg_type == "ping":
                    await self._ws.send(json.dumps({"type": "pong", "t": int(time.time() * 1000)}))
            except websockets.ConnectionClosed:
                logger.warning("WebSocket connection closed, reconnecting...")
                await asyncio.sleep(5)
                await self.connect()
            except Exception as e:
                logger.error("WebSocket error: %s", e)
                await asyncio.sleep(1)

    async def _handle_message(self, data: dict):
        if self.on_message:
            await self.on_message(data)

    async def send_message(self, conversation_id: str, content: str):
        if not self._ws:
            logger.error("WebSocket not connected")
            return

        msg = {
            "type": "message",
            "conversationId": conversation_id,
            "content": content,
            "t": int(time.time() * 1000),
        }
        await self._ws.send(json.dumps(msg))

    async def close(self):
        self._running = False
        if self._ws:
            await self._ws.close()
