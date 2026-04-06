from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.database import get_db
from ..db.models import Trade
from ..trading.tracker import TradeTracker

router = APIRouter(prefix="/api/trades", tags=["trades"])


class CreateTradeRequest(BaseModel):
    lead_id: int
    buy_price: float | None = None


class UpdateTradeRequest(BaseModel):
    status: str
    buy_price: float | None = None
    sell_price: float | None = None
    sell_fees: float | None = None
    shipping_cost: float | None = None
    notes: str | None = None


@router.get("/")
async def list_trades(
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Trade).order_by(Trade.created_at.desc())
    if status:
        stmt = stmt.where(Trade.status == status)
    stmt = stmt.offset(offset).limit(limit)

    result = await db.execute(stmt)
    trades = result.scalars().all()

    return [
        {
            "id": t.id,
            "lead_id": t.lead_id,
            "buy_price": t.buy_price,
            "sell_price": t.sell_price,
            "profit": t.profit,
            "roi": t.roi,
            "status": t.status,
            "notes": t.notes,
            "bought_at": t.bought_at.isoformat() if t.bought_at else None,
            "sold_at": t.sold_at.isoformat() if t.sold_at else None,
            "created_at": t.created_at.isoformat(),
        }
        for t in trades
    ]


@router.post("/")
async def create_trade(body: CreateTradeRequest, db: AsyncSession = Depends(get_db)):
    tracker = TradeTracker(db)
    try:
        trade = await tracker.create_from_lead(body.lead_id, body.buy_price)
        return {"id": trade.id, "status": trade.status}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.patch("/{trade_id}")
async def update_trade(
    trade_id: int,
    body: UpdateTradeRequest,
    db: AsyncSession = Depends(get_db),
):
    tracker = TradeTracker(db)
    kwargs = {}
    if body.buy_price is not None:
        kwargs["buy_price"] = body.buy_price
    if body.sell_price is not None:
        kwargs["sell_price"] = body.sell_price
    if body.sell_fees is not None:
        kwargs["sell_fees"] = body.sell_fees
    if body.shipping_cost is not None:
        kwargs["shipping_cost"] = body.shipping_cost

    try:
        trade = await tracker.update_status(trade_id, body.status, **kwargs)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if body.notes is not None:
        trade.notes = body.notes
        await db.commit()

    return {"id": trade.id, "status": trade.status, "profit": trade.profit}


@router.get("/summary")
async def trade_summary(db: AsyncSession = Depends(get_db)):
    tracker = TradeTracker(db)
    return await tracker.get_summary()
