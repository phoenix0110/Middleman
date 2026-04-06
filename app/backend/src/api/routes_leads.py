from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.database import get_db
from ..db.models import Lead, Product

router = APIRouter(prefix="/api/leads", tags=["leads"])


class LeadUpdateRequest(BaseModel):
    status: str


@router.get("/")
async def list_leads(
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Lead).order_by(Lead.detected_at.desc())
    if status:
        stmt = stmt.where(Lead.status == status)
    stmt = stmt.offset(offset).limit(limit)

    result = await db.execute(stmt)
    leads = result.scalars().all()

    items = []
    for lead in leads:
        product = await db.get(Product, lead.product_id)
        items.append({
            "id": lead.id,
            "product_id": lead.product_id,
            "product_title": product.title if product else "",
            "product_url": product.url if product else "",
            "product_price": product.price if product else 0,
            "score": lead.score,
            "opportunity_size": lead.opportunity_size,
            "risk_score": lead.risk_score,
            "capital_score": lead.capital_score,
            "estimated_buy_price": lead.estimated_buy_price,
            "estimated_sell_price": lead.estimated_sell_price,
            "estimated_margin": lead.estimated_margin,
            "ai_analysis": lead.ai_analysis,
            "status": lead.status,
            "detected_at": lead.detected_at.isoformat(),
        })
    return items


@router.get("/{lead_id}")
async def get_lead(lead_id: int, db: AsyncSession = Depends(get_db)):
    lead = await db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    product = await db.get(Product, lead.product_id)
    return {
        "id": lead.id,
        "product": {
            "id": product.id,
            "title": product.title,
            "price": product.price,
            "description": product.description,
            "url": product.url,
            "seller_name": product.seller_name,
            "location": product.location,
            "image_urls": product.image_urls,
        } if product else None,
        "score": lead.score,
        "opportunity_size": lead.opportunity_size,
        "risk_score": lead.risk_score,
        "capital_score": lead.capital_score,
        "estimated_buy_price": lead.estimated_buy_price,
        "estimated_sell_price": lead.estimated_sell_price,
        "estimated_margin": lead.estimated_margin,
        "ai_analysis": lead.ai_analysis,
        "status": lead.status,
        "detected_at": lead.detected_at.isoformat(),
    }


@router.patch("/{lead_id}")
async def update_lead(
    lead_id: int,
    body: LeadUpdateRequest,
    db: AsyncSession = Depends(get_db),
):
    lead = await db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    valid_statuses = ["new", "reviewing", "approved", "executing", "completed", "expired"]
    if body.status not in valid_statuses:
        raise HTTPException(status_code=400, detail=f"Invalid status. Must be one of: {valid_statuses}")

    lead.status = body.status
    lead.updated_at = datetime.utcnow()
    await db.commit()

    return {"id": lead.id, "status": lead.status}
