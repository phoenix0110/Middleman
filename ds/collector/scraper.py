import asyncio
import logging
import random
import re
from urllib.parse import urlencode

from playwright.async_api import Browser, Page, async_playwright

from . import config
from .cookies import load_cookies

logger = logging.getLogger(__name__)

SEARCH_URL = "https://www.goofish.com/search?q={keyword}"
ITEM_URL = "https://www.goofish.com/item?id={item_id}"
ITEM_LINK_SELECTOR = (
    'a[href*="item?id="], '
    'a[href*="/item/"], '
    'a[href*="m.goofish.com/item"]'
)
SEARCH_RESULTS_API_FRAGMENT = "/h5/mtop.taobao.idlemtopsearch.pc.search/1.0/"
NEXT_PAGE_SELECTOR = (
    "button[class*='search-pagination-arrow-container']"
    ":has([class*='search-pagination-arrow-right'])"
    ":not([disabled])"
)


class XianyuScraper:
    def __init__(self, account_name: str = "default", headless: bool | None = None):
        self.account_name = account_name
        self.headless = headless if headless is not None else config.HEADLESS
        self._pw = None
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
        ctx = await self.browser.new_context(
            viewport={"width": 1366, "height": 768},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
        )

        cookies = load_cookies(self.account_name)
        if cookies:
            await ctx.add_cookies(cookies)
            logger.info("Loaded %d cookies for account '%s'", len(cookies), self.account_name)
        else:
            logger.warning("No cookies for account '%s' — scraping may fail", self.account_name)

        self.page = await ctx.new_page()

    async def close(self):
        if self.browser:
            await self.browser.close()
        if self._pw:
            await self._pw.stop()

    async def _delay(self):
        await asyncio.sleep(random.uniform(config.DELAY_MIN, config.DELAY_MAX))

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------

    async def search(
        self,
        keyword: str,
        *,
        min_price: float | None = None,
        max_price: float | None = None,
        max_pages: int = 3,
    ) -> list[dict]:
        results: list[dict] = []
        current_response = None

        for page_num in range(1, max_pages + 1):
            logger.info("[page %d/%d] Searching '%s'", page_num, max_pages, keyword)
            if page_num == 1:
                params = {"q": keyword}
                search_url = f"https://www.goofish.com/search?{urlencode(params)}"
                try:
                    # Follow ai-goofish-monitor approach: capture search API response first.
                    async with self.page.expect_response(
                        self._is_search_results_response, timeout=30_000
                    ) as response_info:
                        await self.page.goto(
                            search_url, wait_until="domcontentloaded", timeout=60_000
                        )
                    current_response = await response_info.value
                except Exception as e:
                    logger.warning("Search API capture failed on page 1: %s", e)
                    current_response = None
            else:
                current_response = await self._advance_page_and_wait_response(page_num)
                if current_response is None:
                    logger.info("No next page response captured, stopping at page %d", page_num)
                    break

            await self._delay()
            items: list[dict] = []
            if current_response and current_response.ok:
                try:
                    payload = await current_response.json()
                    items = self._extract_items_from_search_api(payload)
                    logger.info("Parsed %d items from search API on page %d", len(items), page_num)
                except Exception as e:
                    logger.warning("Parse search API response failed on page %d: %s", page_num, e)

            if not items:
                items = await self._extract_cards()

            if not items:
                logger.info("No items on page %d, stopping", page_num)
                break

            for item in items:
                price = item.get("price", 0)
                if min_price is not None and price < min_price:
                    continue
                if max_price is not None and price > max_price:
                    continue
                results.append(item)

            logger.info("  → %d items extracted (%d after filters)", len(items), len(results))
            await self._delay()

        return results

    @staticmethod
    def _is_search_results_response(response) -> bool:
        request = getattr(response, "request", None)
        method = getattr(request, "method", "")
        return SEARCH_RESULTS_API_FRAGMENT in response.url and method == "POST"

    async def _advance_page_and_wait_response(self, page_num: int):
        next_button = self.page.locator(NEXT_PAGE_SELECTOR).first
        if await next_button.count() == 0:
            return None
        try:
            await next_button.scroll_into_view_if_needed()
            async with self.page.expect_response(
                self._is_search_results_response, timeout=20_000
            ) as response_info:
                await next_button.click(timeout=10_000)
            await self._delay()
            return await response_info.value
        except Exception as e:
            logger.warning("Advance to page %d failed: %s", page_num, e)
            return None

    def _extract_items_from_search_api(self, payload: dict) -> list[dict]:
        result = []
        rows = (((payload or {}).get("data") or {}).get("resultList") or [])
        for row in rows:
            main = (
                (((row.get("data") or {}).get("item") or {}).get("main") or {}).get("exContent")
                or {}
            )
            click_args = (
                ((((row.get("data") or {}).get("item") or {}).get("main") or {})
                .get("clickParam", {})
                .get("args", {}))
                or {}
            )

            target_url = str(main.get("targetUrl") or "")
            if target_url.startswith("fleamarket://"):
                target_url = target_url.replace("fleamarket://", "https://www.goofish.com/")
            elif target_url.startswith("//"):
                target_url = "https:" + target_url

            item_id = str(main.get("itemId") or click_args.get("itemId") or "")
            if not item_id:
                m = re.search(r"(?:id=|/item/)(\d+)", target_url)
                if m:
                    item_id = m.group(1)
            if not item_id:
                continue

            title = str(main.get("title") or "").strip()
            price = self._parse_price_parts(main.get("price"))
            seller = str(main.get("userNickName") or "").strip()
            location = str(main.get("area") or "").strip()
            want_count = self._parse_int(str(click_args.get("wantNum") or "0"))
            image_url = str(main.get("picUrl") or "")
            detail_url = target_url or f"https://www.goofish.com/item?id={item_id}"

            result.append(
                {
                    "xianyu_id": item_id,
                    "title": title,
                    "price": price,
                    "seller_name": seller,
                    "location": location,
                    "image_url": image_url,
                    "url": detail_url,
                    "want_count": want_count,
                }
            )
        return result

    async def _extract_cards(self) -> list[dict]:
        items = []
        cards = []
        # Prefer old container-based selectors, but do not hard fail if class names changed.
        try:
            await self.page.wait_for_selector(
                '[class*="feeds-items"], [class*="searchList"], ' + ITEM_LINK_SELECTOR,
                timeout=12_000,
            )
        except Exception:
            logger.warning("Search results container not found, trying link-based fallback")

        for selector in (
            '[class*="item-card"]',
            '[class*="feedItem"]',
            '[class*="feed-card"]',
            '[class*="search-item"]',
            "article",
            "li",
        ):
            cards = await self.page.query_selector_all(selector)
            if cards:
                break

        if not cards:
            cards = await self.page.query_selector_all(ITEM_LINK_SELECTOR)
            if cards:
                logger.info("Using fallback selectors: %d link nodes", len(cards))
            else:
                logger.warning("No result cards or item links found")
                return items
        seen_ids: set[str] = set()
        for card in cards:
            try:
                parsed = await self._parse_card(card)
                if parsed and parsed.get("xianyu_id") and parsed["xianyu_id"] not in seen_ids:
                    items.append(parsed)
                    seen_ids.add(parsed["xianyu_id"])
            except Exception as e:
                logger.debug("Card parse error: %s", e)

        return items

    async def _parse_card(self, card) -> dict | None:
        href = await card.get_attribute("href")
        if not href:
            link = await card.query_selector("a")
            href = await link.get_attribute("href") if link else ""

        item_id = ""
        if href:
            m = re.search(r"(?:id=|/item/)(\d+)", href)
            if m:
                item_id = m.group(1)

        if not item_id:
            return None

        link_text = ""
        if await card.evaluate("el => el.tagName.toLowerCase()") == "a":
            link_text = (await card.inner_text()).strip()

        title = await self._text(card, '[class*="title"], [class*="name"]')
        if not title:
            title = link_text
        price = self._parse_number(await self._text(card, '[class*="price"]'))
        seller = await self._text(card, '[class*="seller"], [class*="user"]')
        location = await self._text(card, '[class*="area"], [class*="location"]')
        want = self._parse_int(await self._text(card, '[class*="want"], [class*="like"]'))

        img_el = await card.query_selector("img")
        image_url = await img_el.get_attribute("src") if img_el else ""

        return {
            "xianyu_id": item_id,
            "title": title,
            "price": price,
            "seller_name": seller,
            "location": location,
            "image_url": image_url or "",
            "url": f"https://www.goofish.com/item?id={item_id}",
            "want_count": want,
        }

    # ------------------------------------------------------------------
    # Detail page (optional deep scrape)
    # ------------------------------------------------------------------

    async def get_detail(self, item_id: str) -> dict | None:
        url = ITEM_URL.format(item_id=item_id)
        try:
            await self.page.goto(url, wait_until="networkidle", timeout=30_000)
        except Exception as e:
            logger.error("Detail navigation failed for %s: %s", item_id, e)
            return None

        await self._delay()

        title = await self._text(self.page, "h1, [class*='title']")
        price = self._parse_number(await self._text(self.page, "[class*='price']"))
        desc = await self._text(self.page, "[class*='desc'], [class*='content']")
        seller = await self._text(self.page, "[class*='seller'], [class*='userInfo']")

        imgs = await self.page.query_selector_all("[class*='image'] img, [class*='gallery'] img")
        image_urls = []
        for img in imgs:
            src = await img.get_attribute("src")
            if src:
                image_urls.append(src)

        return {
            "xianyu_id": item_id,
            "title": title,
            "price": price,
            "description": desc,
            "seller_name": seller,
            "image_url": image_urls[0] if image_urls else "",
            "url": url,
        }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    async def _text(parent, selector: str) -> str:
        el = await parent.query_selector(selector)
        return (await el.inner_text()).strip() if el else ""

    @staticmethod
    def _parse_number(text: str) -> float:
        if "万" in text:
            nums = re.findall(r"[\d.]+", text)
            return float(nums[0]) * 10000 if nums else 0.0
        nums = re.findall(r"[\d.]+", text)
        return float(nums[0]) if nums else 0.0

    def _parse_price_parts(self, parts) -> float:
        if isinstance(parts, list):
            text = "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict))
            return self._parse_number(text)
        if isinstance(parts, str):
            return self._parse_number(parts)
        return 0.0

    @staticmethod
    def _parse_int(text: str) -> int:
        nums = re.findall(r"\d+", text)
        return int(nums[0]) if nums else 0
