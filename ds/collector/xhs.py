"""Xiaohongshu collector via MCP Streamable HTTP.

Connects to a running xiaohongshu-mcp server to search for arbitrage
signals and optionally fetch post details with engagement data.
"""

import asyncio
import logging
import random
import uuid

import httpx

from . import config

logger = logging.getLogger(__name__)

SEED_KEYWORDS: list[str] = [
    "闲鱼捡漏",
    "闲鱼倒卖",
    "二手赚差价",
    "倒卖赚钱",
    "低买高卖",
    "闲鱼副业",
    "二手转卖",
    "闲鱼热门",
    "闲鱼爆款",
]


class McpClient:
    """Minimal MCP client over Streamable HTTP (JSON-RPC 2.0)."""

    def __init__(self, base_url: str | None = None, timeout: float = 60):
        self._url = base_url or config.XHS_MCP_URL
        self._session_id: str | None = None
        self._client = httpx.AsyncClient(timeout=timeout)

    async def close(self):
        await self._client.aclose()

    async def _call(self, method: str, params: dict | None = None) -> dict:
        payload = {
            "jsonrpc": "2.0",
            "id": str(uuid.uuid4()),
            "method": method,
            "params": params or {},
        }
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self._session_id:
            headers["Mcp-Session-Id"] = self._session_id

        resp = await self._client.post(self._url, json=payload, headers=headers)
        resp.raise_for_status()

        if "mcp-session-id" in resp.headers:
            self._session_id = resp.headers["mcp-session-id"]

        data = resp.json()
        if isinstance(data, list):
            data = data[0]
        if "error" in data:
            raise RuntimeError(f"MCP error: {data['error']}")
        return data.get("result", {})

    async def initialize(self):
        """Perform MCP initialize handshake."""
        await self._call("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "ds-collector", "version": "0.1.0"},
        })

    async def call_tool(self, name: str, arguments: dict | None = None) -> dict:
        return await self._call("tools/call", {
            "name": name,
            "arguments": arguments or {},
        })


class XhsCollector:
    """Searches Xiaohongshu via MCP and returns structured post dicts."""

    def __init__(self, mcp: McpClient):
        self.mcp = mcp

    async def search(
        self,
        keyword: str,
        *,
        sort_by: str = "综合",
        publish_time: str = "不限",
    ) -> list[dict]:
        result = await self.mcp.call_tool("search_feeds", {
            "keyword": keyword,
            "filters": {
                "sort_by": sort_by,
                "publish_time": publish_time,
            },
        })
        return self._parse_search_result(result, keyword)

    async def get_detail(self, feed_id: str, xsec_token: str) -> dict | None:
        try:
            result = await self.mcp.call_tool("get_feed_detail", {
                "feed_id": feed_id,
                "xsec_token": xsec_token,
            })
            return self._parse_detail_result(result)
        except Exception as e:
            logger.warning("Failed to get detail for %s: %s", feed_id, e)
            return None

    # ------------------------------------------------------------------

    @staticmethod
    def _extract_text(result: dict) -> str:
        """Pull plain text out of an MCP tool result envelope."""
        content = result.get("content", [])
        if isinstance(content, list):
            parts = [c.get("text", "") for c in content if isinstance(c, dict)]
            return "\n".join(parts)
        return str(content)

    def _parse_search_result(self, result: dict, keyword: str) -> list[dict]:
        import json as _json

        text = self._extract_text(result)
        posts: list[dict] = []

        try:
            data = _json.loads(text)
        except (_json.JSONDecodeError, TypeError):
            logger.warning("Could not parse search result as JSON, treating as raw text")
            if text.strip():
                posts.append({
                    "feed_id": f"raw-{uuid.uuid4().hex[:8]}",
                    "keyword": keyword,
                    "title": text[:200],
                    "content": text,
                })
            return posts

        items = data if isinstance(data, list) else data.get("items", data.get("feeds", [data]))
        for item in items:
            if not isinstance(item, dict):
                continue
            feed_id = str(
                item.get("feed_id", item.get("id", item.get("note_id", "")))
            )
            if not feed_id:
                continue
            posts.append({
                "feed_id": feed_id,
                "xsec_token": item.get("xsec_token", ""),
                "keyword": keyword,
                "title": item.get("title", item.get("display_title", "")),
                "content": item.get("content", item.get("desc", "")),
                "url": item.get("url", item.get("note_url", "")),
                "likes": _int(item.get("likes", item.get("liked_count", 0))),
                "comments": _int(item.get("comments", item.get("comment_count", 0))),
                "collects": _int(item.get("collects", item.get("collected_count", 0))),
                "shares": _int(item.get("shares", item.get("shared_count", 0))),
                "author_name": _nested_str(item, "user", "nickname")
                    or item.get("author", ""),
                "author_id": _nested_str(item, "user", "user_id")
                    or item.get("author_id", ""),
                "note_type": item.get("note_type", item.get("type", "")),
            })
        return posts

    def _parse_detail_result(self, result: dict) -> dict:
        import json as _json

        text = self._extract_text(result)
        try:
            data = _json.loads(text)
        except (_json.JSONDecodeError, TypeError):
            return {"content": text}

        if isinstance(data, dict):
            return {
                "content": data.get("content", data.get("desc", text)),
                "likes": _int(data.get("likes", data.get("liked_count", 0))),
                "comments": _int(data.get("comments", data.get("comment_count", 0))),
                "collects": _int(data.get("collects", data.get("collected_count", 0))),
                "shares": _int(data.get("shares", data.get("shared_count", 0))),
            }
        return {"content": text}


async def collect(
    keywords: list[str] | None = None,
    *,
    fetch_detail: bool = False,
    sort_by: str = "综合",
    publish_time: str = "不限",
    delay_range: tuple[float, float] = (2.0, 5.0),
) -> list[dict]:
    """Run a full collection pass. Returns all collected post dicts."""
    keywords = keywords or SEED_KEYWORDS
    mcp = McpClient()
    try:
        await mcp.initialize()
        collector = XhsCollector(mcp)
        all_posts: list[dict] = []

        for kw in keywords:
            logger.info("Searching XHS for '%s'", kw)
            try:
                posts = await collector.search(kw, sort_by=sort_by, publish_time=publish_time)
                logger.info("  → %d posts from '%s'", len(posts), kw)
                all_posts.extend(posts)
            except Exception as e:
                logger.error("Search failed for '%s': %s", kw, e)
            await asyncio.sleep(random.uniform(*delay_range))

        if fetch_detail:
            for post in all_posts:
                token = post.get("xsec_token", "")
                if not token:
                    continue
                detail = await collector.get_detail(post["feed_id"], token)
                if detail:
                    post["content"] = detail.get("content", post.get("content", ""))
                    for key in ("likes", "comments", "collects", "shares"):
                        if detail.get(key):
                            post[key] = detail[key]
                await asyncio.sleep(random.uniform(*delay_range))

        return all_posts
    finally:
        await mcp.close()


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

def _int(value) -> int:
    if isinstance(value, int):
        return value
    try:
        return int(str(value).replace(",", ""))
    except (ValueError, TypeError):
        return 0


def _nested_str(d: dict, *keys: str) -> str:
    current = d
    for k in keys:
        if not isinstance(current, dict):
            return ""
        current = current.get(k, "")
    return str(current) if current else ""
