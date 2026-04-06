from sqlalchemy import func, select
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.database import get_db
from ..db.models import Lead, Product, Trade

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/summary")
async def get_summary(db: AsyncSession = Depends(get_db)):
    products_count = await db.scalar(select(func.count(Product.id)))
    leads_count = await db.scalar(select(func.count(Lead.id)))
    active_leads = await db.scalar(
        select(func.count(Lead.id)).where(Lead.status.in_(["new", "reviewing", "approved"]))
    )
    active_trades = await db.scalar(
        select(func.count(Trade.id)).where(
            Trade.status.notin_(["completed", "cancelled"])
        )
    )
    completed_trades = await db.scalar(
        select(func.count(Trade.id)).where(Trade.status == "completed")
    )
    total_profit = await db.scalar(
        select(func.sum(Trade.profit)).where(Trade.status == "completed")
    ) or 0
    capital_deployed = await db.scalar(
        select(func.sum(Trade.buy_price)).where(
            Trade.status.in_(["sourced", "in_hand", "listed"])
        )
    ) or 0

    return {
        "products_scraped": products_count or 0,
        "total_leads": leads_count or 0,
        "active_leads": active_leads or 0,
        "active_trades": active_trades or 0,
        "completed_trades": completed_trades or 0,
        "total_profit": round(total_profit, 2),
        "capital_deployed": round(capital_deployed, 2),
    }


@router.get("/recent-leads")
async def get_recent_leads(limit: int = 10, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Lead)
        .order_by(Lead.detected_at.desc())
        .limit(limit)
    )
    leads = result.scalars().all()

    items = []
    for lead in leads:
        product = await db.get(Product, lead.product_id)
        items.append({
            "id": lead.id,
            "product_title": product.title if product else "",
            "product_url": product.url if product else "",
            "score": lead.score,
            "estimated_buy_price": lead.estimated_buy_price,
            "estimated_sell_price": lead.estimated_sell_price,
            "estimated_margin": lead.estimated_margin,
            "status": lead.status,
            "detected_at": lead.detected_at.isoformat(),
        })
    return items


@router.get("/profit-history")
async def get_profit_history(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Trade)
        .where(Trade.status == "completed")
        .order_by(Trade.sold_at.asc())
    )
    trades = result.scalars().all()

    cumulative = 0
    history = []
    for t in trades:
        cumulative += t.profit or 0
        history.append({
            "date": t.sold_at.isoformat() if t.sold_at else t.updated_at.isoformat(),
            "profit": t.profit or 0,
            "cumulative": round(cumulative, 2),
        })
    return history
