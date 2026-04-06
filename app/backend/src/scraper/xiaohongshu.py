"""Xiaohongshu intelligence collector via MCP search.

Uses the xiaohongshu MCP server to query for market intelligence
(trending items, retail prices, demand signals) across categories.
"""

import logging
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from ..db.models import XhsIntelligence

logger = logging.getLogger(__name__)


class XhsCollector:
    """Collects market intelligence from Xiaohongshu via MCP tool calls.

    This class is designed to be called from the application when an MCP
    client is available. The actual MCP connection is managed externally;
    this class processes search results and persists them.
    """

    QUERY_TEMPLATES = [
        "{category} 闲鱼捡漏",
        "{category} 二手价格",
        "{category} 限量 转卖",
        "{category} 溢价 值得买",
        "{category} 闲鱼 低价",
    ]

    def __init__(self, session: AsyncSession):
        self.session = session

    def build_queries(self, category_name: str, extra_keywords: list[str] | None = None) -> list[str]:
        queries = [t.format(category=category_name) for t in self.QUERY_TEMPLATES]
        if extra_keywords:
            for kw in extra_keywords:
                queries.append(f"{category_name} {kw}")
        return queries

    async def save_results(
        self,
        results: list[dict],
        query: str,
        category_id: int | None = None,
    ) -> int:
        """Persist MCP search results to the database.

        Each result dict is expected to have:
          - title: str
          - content: str (snippet / summary)
          - url: str
          - engagement_score: int (likes + comments + collects)
        """
        saved = 0
        for r in results:
            record = XhsIntelligence(
                category_id=category_id,
                query=query,
                source="xiaohongshu",
                title=r.get("title", ""),
                content=r.get("content", ""),
                url=r.get("url", ""),
                engagement_score=r.get("engagement_score", 0),
                collected_at=datetime.utcnow(),
            )
            self.session.add(record)
            saved += 1

        await self.session.commit()
        logger.info("Saved %d XHS intelligence records for query '%s'", saved, query)
        return saved


async def collect_xhs_intelligence(
    session: AsyncSession,
    mcp_search_fn,
    category_name: str,
    category_id: int | None = None,
    extra_keywords: list[str] | None = None,
) -> int:
    """High-level helper: build queries, call MCP search, persist results.

    Args:
        session: DB session
        mcp_search_fn: async callable(query: str) -> list[dict]
            The MCP tool function for Xiaohongshu search.
        category_name: Category to search for.
        category_id: Optional FK to categories table.
        extra_keywords: Additional search terms to append.
    """
    collector = XhsCollector(session)
    queries = collector.build_queries(category_name, extra_keywords)

    total_saved = 0
    for query in queries:
        try:
            results = await mcp_search_fn(query)
            if results:
                total_saved += await collector.save_results(results, query, category_id)
        except Exception as e:
            logger.error("XHS search failed for '%s': %s", query, e)

    return total_saved
