"""Trade lifecycle management.

Tracks items through the arbitrage pipeline:
sourced -> in_hand -> listed -> sold -> shipped -> completed
"""

import logging
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.models import Lead, Product, Trade

logger = logging.getLogger(__name__)


class TradeTracker:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_from_lead(self, lead_id: int, buy_price: float | None = None) -> Trade:
        lead = await self.session.get(Lead, lead_id)
        if not lead:
            raise ValueError(f"Lead {lead_id} not found")

        trade = Trade(
            lead_id=lead_id,
            buy_price=buy_price or lead.estimated_buy_price,
            status="sourced",
            created_at=datetime.utcnow(),
        )
        self.session.add(trade)

        lead.status = "executing"
        lead.updated_at = datetime.utcnow()

        await self.session.commit()
        await self.session.refresh(trade)
        logger.info("Created trade %d from lead %d", trade.id, lead_id)
        return trade

    async def update_status(self, trade_id: int, new_status: str, **kwargs) -> Trade:
        valid_transitions = {
            "sourced": ["in_hand", "cancelled"],
            "in_hand": ["listed", "cancelled"],
            "listed": ["sold", "cancelled"],
            "sold": ["shipped", "cancelled"],
            "shipped": ["completed"],
            "cancelled": [],
            "completed": [],
        }

        trade = await self.session.get(Trade, trade_id)
        if not trade:
            raise ValueError(f"Trade {trade_id} not found")

        if new_status not in valid_transitions.get(trade.status, []):
            raise ValueError(f"Invalid transition: {trade.status} -> {new_status}")

        trade.status = new_status
        trade.updated_at = datetime.utcnow()

        if new_status == "in_hand" and "buy_price" in kwargs:
            trade.buy_price = kwargs["buy_price"]
            trade.bought_at = datetime.utcnow()

        if new_status == "sold":
            trade.sell_price = kwargs.get("sell_price", trade.sell_price)
            trade.sell_fees = kwargs.get("sell_fees", trade.sell_fees)
            trade.shipping_cost = kwargs.get("shipping_cost", trade.shipping_cost)
            trade.sold_at = datetime.utcnow()
            self._calculate_profit(trade)

        if new_status == "completed" and trade.lead_id:
            lead = await self.session.get(Lead, trade.lead_id)
            if lead:
                lead.status = "completed"

        await self.session.commit()
        await self.session.refresh(trade)
        return trade

    def _calculate_profit(self, trade: Trade):
        if trade.sell_price is None:
            return
        total_cost = trade.buy_price + trade.buy_fees + trade.shipping_cost
        total_revenue = trade.sell_price - trade.sell_fees
        trade.profit = round(total_revenue - total_cost, 2)
        trade.roi = round((trade.profit / total_cost) * 100, 2) if total_cost > 0 else 0

    async def get_summary(self) -> dict:
        result = await self.session.execute(
            select(
                func.count(Trade.id).label("total"),
                func.sum(Trade.profit).label("total_profit"),
                func.avg(Trade.roi).label("avg_roi"),
            ).where(Trade.status == "completed")
        )
        row = result.one()

        active = await self.session.execute(
            select(func.count(Trade.id)).where(
                Trade.status.notin_(["completed", "cancelled"])
            )
        )
        active_count = active.scalar()

        capital_deployed = await self.session.execute(
            select(func.sum(Trade.buy_price)).where(
                Trade.status.in_(["sourced", "in_hand", "listed"])
            )
        )
        capital = capital_deployed.scalar() or 0

        return {
            "completed_trades": row.total or 0,
            "total_profit": round(row.total_profit or 0, 2),
            "avg_roi_pct": round(row.avg_roi or 0, 2),
            "active_trades": active_count or 0,
            "capital_deployed": round(capital, 2),
        }
