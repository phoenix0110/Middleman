"""Lead detection engine.

Evaluates scraped products against configurable rules to identify
arbitrage opportunities. Rules are loaded from a YAML config that
the DS team maintains.
"""

import json
import logging
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.models import Lead, Product
from ..notify.notifier import notify

logger = logging.getLogger(__name__)

DEFAULT_RULES_PATH = Path("app/backend/lead_rules.json")


class LeadRule:
    def __init__(self, rule_dict: dict):
        self.category_id: int | None = rule_dict.get("category_id")
        self.keywords: list[str] = rule_dict.get("keywords", [])
        self.max_buy_price: float = rule_dict.get("max_buy_price", float("inf"))
        self.min_sell_price: float = rule_dict.get("min_sell_price", 0)
        self.min_margin_pct: float = rule_dict.get("min_margin_pct", 10.0)
        self.min_want_count: int = rule_dict.get("min_want_count", 0)
        self.freshness_hours: int = rule_dict.get("freshness_hours", 48)
        self.risk_weight: float = rule_dict.get("risk_weight", 1.0)
        self.capital_weight: float = rule_dict.get("capital_weight", 1.0)


def load_rules(path: Path | None = None) -> list[LeadRule]:
    path = path or DEFAULT_RULES_PATH
    if not path.exists():
        logger.warning("No lead rules file at %s, using empty ruleset", path)
        return []

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    return [LeadRule(r) for r in data.get("rules", [])]


class LeadDetector:
    def __init__(self, session: AsyncSession, rules: list[LeadRule] | None = None):
        self.session = session
        self.rules = rules or load_rules()

    async def scan(self) -> list[Lead]:
        detected = []

        for rule in self.rules:
            products = await self._find_candidates(rule)
            for product in products:
                lead = self._evaluate(product, rule)
                if lead:
                    detected.append(lead)

        if detected:
            self.session.add_all(detected)
            await self.session.commit()
            logger.info("Detected %d new leads", len(detected))

            for lead in detected:
                await self._notify_lead(lead)

        return detected

    async def _find_candidates(self, rule: LeadRule) -> list[Product]:
        stmt = select(Product).where(Product.price <= rule.max_buy_price)

        if rule.category_id:
            stmt = stmt.where(Product.category_id == rule.category_id)

        if rule.keywords:
            for kw in rule.keywords:
                stmt = stmt.where(Product.title.contains(kw))

        if rule.min_want_count > 0:
            stmt = stmt.where(Product.want_count >= rule.min_want_count)

        existing_leads = await self.session.execute(
            select(Lead.product_id)
        )
        existing_ids = {row[0] for row in existing_leads.fetchall()}
        stmt = stmt.where(Product.id.notin_(existing_ids))

        result = await self.session.execute(stmt.limit(200))
        return list(result.scalars().all())

    def _evaluate(self, product: Product, rule: LeadRule) -> Lead | None:
        margin = rule.min_sell_price - product.price
        margin_pct = (margin / product.price * 100) if product.price > 0 else 0

        if margin_pct < rule.min_margin_pct:
            return None

        opportunity = min(margin_pct / 100, 1.0) * 10
        risk = max(0, 10 - product.want_count) * rule.risk_weight
        capital = min(product.price / 1000, 1.0) * 10 * rule.capital_weight

        score = opportunity * 0.5 - risk * 0.3 - capital * 0.2

        return Lead(
            product_id=product.id,
            category_id=rule.category_id,
            score=round(score, 2),
            opportunity_size=round(opportunity, 2),
            risk_score=round(risk, 2),
            capital_score=round(capital, 2),
            estimated_buy_price=product.price,
            estimated_sell_price=rule.min_sell_price,
            estimated_margin=round(margin, 2),
            status="new",
            detected_at=datetime.utcnow(),
        )

    async def _notify_lead(self, lead: Lead):
        product = await self.session.get(Product, lead.product_id)
        if not product:
            return

        title = f"New Lead: {product.title[:50]}"
        message = (
            f"Price: ¥{lead.estimated_buy_price:.0f} → ¥{lead.estimated_sell_price:.0f}\n"
            f"Margin: ¥{lead.estimated_margin:.0f} | Score: {lead.score}"
        )
        await notify(title, message, product.url)
