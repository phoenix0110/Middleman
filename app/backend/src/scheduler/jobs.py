"""APScheduler job definitions for periodic scraping and lead detection."""

import logging
from datetime import datetime

from sqlalchemy import select

from ..db.database import async_session
from ..db.models import ScrapeTask
from ..leads.detector import LeadDetector, load_rules
from ..scraper.xianyu import XianyuScraper, save_products

logger = logging.getLogger(__name__)


async def run_scrape_task(task_id: int):
    async with async_session() as session:
        task = await session.get(ScrapeTask, task_id)
        if not task or not task.is_active:
            return

        logger.info("Running scrape task: %s (keywords: %s)", task.name, task.keywords)

        try:
            async with XianyuScraper() as scraper:
                keywords = [k.strip() for k in task.keywords.split(",")]
                for keyword in keywords:
                    items = await scraper.search(
                        keyword=keyword,
                        min_price=task.min_price,
                        max_price=task.max_price,
                        max_pages=task.max_pages,
                    )
                    await save_products(items, keyword, task.category_id)

            task.last_run_at = datetime.utcnow()
            await session.commit()
            logger.info("Scrape task '%s' completed", task.name)
        except Exception as e:
            logger.error("Scrape task '%s' failed: %s", task.name, e)


async def run_lead_detection():
    async with async_session() as session:
        detector = LeadDetector(session)
        leads = await detector.scan()
        logger.info("Lead detection completed: %d leads found", len(leads))


async def run_all_active_tasks():
    async with async_session() as session:
        result = await session.execute(
            select(ScrapeTask).where(ScrapeTask.is_active == True)
        )
        tasks = result.scalars().all()

    for task in tasks:
        await run_scrape_task(task.id)

    await run_lead_detection()
