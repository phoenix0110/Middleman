import asyncio
import logging
import random
import re
from datetime import datetime

from playwright.async_api import Browser, Page, async_playwright
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..db.database import async_session
from ..db.models import PriceHistory, Product
from .cookies import load_cookies

logger = logging.getLogger(__name__)

XIANYU_SEARCH_URL = "https://www.goofish.com/search?q={keyword}"
XIANYU_ITEM_URL = "https://www.goofish.com/item?id={item_id}"


class XianyuScraper:
    def __init__(self, account_name: str = "default", headless: bool | None = None):
        self.account_name = account_name
        self.headless = headless if headless is not None else settings.run_headless
        self.browser: Browser | None = None
        self.page: Page | None = None

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, *args):
        await self.close()

    async def start(self):
        self._pw = await async_playwright().start()
        self.browser = await self._pw.chromium.launch(headless=self.headless)
        context = await self.browser.new_context(
            viewport={"width": 1366, "height": 768},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
        )

        cookies = load_cookies(self.account_name)
        if cookies:
            await context.add_cookies(cookies)
            logger.info("Loaded %d cookies for account %s", len(cookies), self.account_name)
        else:
            logger.warning("No cookies found for account %s", self.account_name)

        self.page = await context.new_page()

    async def close(self):
        if self.browser:
            await self.browser.close()
        if self._pw:
            await self._pw.stop()

    async def _random_delay(self):
        delay = random.uniform(settings.scrape_delay_min, settings.scrape_delay_max)
        await asyncio.sleep(delay)

    async def search(
        self,
        keyword: str,
        min_price: float | None = None,
        max_price: float | None = None,
        max_pages: int = 3,
    ) -> list[dict]:
        all_items = []

        for page_num in range(1, max_pages + 1):
            url = XIANYU_SEARCH_URL.format(keyword=keyword)
            if page_num > 1:
                url += f"&page={page_num}"

            logger.info("Scraping page %d for keyword '%s'", page_num, keyword)
            await self.page.goto(url, wait_until="networkidle", timeout=30000)
            await self._random_delay()

            items = await self._extract_search_results()

            for item in items:
                if min_price is not None and item["price"] < min_price:
                    continue
                if max_price is not None and item["price"] > max_price:
                    continue
                all_items.append(item)

            logger.info("Found %d items on page %d", len(items), page_num)

            if len(items) == 0:
                break
            await self._random_delay()

        return all_items

    async def _extract_search_results(self) -> list[dict]:
        items = []
        try:
            await self.page.wait_for_selector('[class*="feeds-items"]', timeout=10000)
        except Exception:
            logger.warning("No search results container found")
            return items

        cards = await self.page.query_selector_all('[class*="item-card"]')
        if not cards:
            cards = await self.page.query_selector_all('[class*="feedItem"]')

        for card in cards:
            try:
                item = await self._parse_card(card)
                if item and item.get("xianyu_id"):
                    items.append(item)
            except Exception as e:
                logger.debug("Failed to parse card: %s", e)

        return items

    async def _parse_card(self, card) -> dict | None:
        link = await card.query_selector("a")
        href = await link.get_attribute("href") if link else ""

        item_id = ""
        if href:
            match = re.search(r"id=(\d+)", href)
            if match:
                item_id = match.group(1)
            elif re.match(r"/item/\d+", href):
                item_id = href.split("/")[-1].split("?")[0]

        if not item_id:
            return None

        title_el = await card.query_selector('[class*="title"], [class*="name"]')
        title = await title_el.inner_text() if title_el else ""

        price_el = await card.query_selector('[class*="price"]')
        price_text = await price_el.inner_text() if price_el else "0"
        price = self._parse_price(price_text)

        seller_el = await card.query_selector('[class*="seller"], [class*="user"]')
        seller_name = await seller_el.inner_text() if seller_el else ""

        location_el = await card.query_selector('[class*="area"], [class*="location"]')
        location = await location_el.inner_text() if location_el else ""

        img_el = await card.query_selector("img")
        image_url = await img_el.get_attribute("src") if img_el else ""

        want_el = await card.query_selector('[class*="want"], [class*="like"]')
        want_text = await want_el.inner_text() if want_el else "0"
        want_count = self._parse_int(want_text)

        return {
            "xianyu_id": item_id,
            "title": title.strip(),
            "price": price,
            "seller_name": seller_name.strip(),
            "location": location.strip(),
            "image_urls": image_url,
            "url": f"https://www.goofish.com/item?id={item_id}",
            "want_count": want_count,
        }

    @staticmethod
    def _parse_price(text: str) -> float:
        nums = re.findall(r"[\d.]+", text)
        return float(nums[0]) if nums else 0.0

    @staticmethod
    def _parse_int(text: str) -> int:
        nums = re.findall(r"\d+", text)
        return int(nums[0]) if nums else 0

    async def get_item_detail(self, item_id: str) -> dict | None:
        url = XIANYU_ITEM_URL.format(item_id=item_id)
        await self.page.goto(url, wait_until="networkidle", timeout=30000)
        await self._random_delay()

        try:
            title_el = await self.page.query_selector("h1, [class*='title']")
            title = await title_el.inner_text() if title_el else ""

            price_el = await self.page.query_selector("[class*='price']")
            price_text = await price_el.inner_text() if price_el else "0"

            desc_el = await self.page.query_selector("[class*='desc'], [class*='content']")
            description = await desc_el.inner_text() if desc_el else ""

            seller_el = await self.page.query_selector("[class*='seller'], [class*='userInfo']")
            seller_name = await seller_el.inner_text() if seller_el else ""

            imgs = await self.page.query_selector_all("[class*='image'] img, [class*='gallery'] img")
            image_urls = []
            for img in imgs:
                src = await img.get_attribute("src")
                if src:
                    image_urls.append(src)

            return {
                "xianyu_id": item_id,
                "title": title.strip(),
                "price": self._parse_price(price_text),
                "description": description.strip(),
                "seller_name": seller_name.strip(),
                "image_urls": "|".join(image_urls),
                "url": url,
            }
        except Exception as e:
            logger.error("Failed to get detail for item %s: %s", item_id, e)
            return None


async def save_products(items: list[dict], keyword: str, category_id: int | None = None):
    async with async_session() as session:
        saved = 0
        for item in items:
            existing = await session.execute(
                select(Product).where(Product.xianyu_id == item["xianyu_id"])
            )
            product = existing.scalar_one_or_none()

            if product:
                if product.price != item["price"]:
                    session.add(PriceHistory(product_id=product.id, price=item["price"]))
                    product.price = item["price"]
                continue

            product = Product(
                xianyu_id=item["xianyu_id"],
                title=item.get("title", ""),
                description=item.get("description", ""),
                price=item.get("price", 0.0),
                image_urls=item.get("image_urls", ""),
                url=item.get("url", ""),
                seller_name=item.get("seller_name", ""),
                location=item.get("location", ""),
                want_count=item.get("want_count", 0),
                category_id=category_id,
                search_keyword=keyword,
                scraped_at=datetime.utcnow(),
            )
            session.add(product)
            saved += 1

        await session.commit()
        logger.info("Saved %d new products for keyword '%s'", saved, keyword)
        return saved
