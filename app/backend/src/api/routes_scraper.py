import asyncio
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.database import get_db
from ..db.models import Category, ScrapeTask
from ..scheduler.jobs import run_scrape_task
from ..scraper.cookies import list_accounts, parse_cookie_string, save_cookies

router = APIRouter(prefix="/api/scraper", tags=["scraper"])


class CreateTaskRequest(BaseModel):
    name: str
    keywords: str
    min_price: float | None = None
    max_price: float | None = None
    region: str = ""
    category_id: int | None = None
    cron_expression: str = ""
    max_pages: int = 5


class ImportCookiesRequest(BaseModel):
    account_name: str = "default"
    cookies_str: str


@router.get("/tasks")
async def list_tasks(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ScrapeTask).order_by(ScrapeTask.created_at.desc()))
    tasks = result.scalars().all()
    return [
        {
            "id": t.id,
            "name": t.name,
            "keywords": t.keywords,
            "min_price": t.min_price,
            "max_price": t.max_price,
            "region": t.region,
            "cron_expression": t.cron_expression,
            "max_pages": t.max_pages,
            "is_active": t.is_active,
            "last_run_at": t.last_run_at.isoformat() if t.last_run_at else None,
            "created_at": t.created_at.isoformat(),
        }
        for t in tasks
    ]


@router.post("/tasks")
async def create_task(body: CreateTaskRequest, db: AsyncSession = Depends(get_db)):
    task = ScrapeTask(
        name=body.name,
        keywords=body.keywords,
        min_price=body.min_price,
        max_price=body.max_price,
        region=body.region,
        category_id=body.category_id,
        cron_expression=body.cron_expression,
        max_pages=body.max_pages,
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    return {"id": task.id, "name": task.name}


@router.post("/tasks/{task_id}/run")
async def trigger_task(task_id: int, background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_db)):
    task = await db.get(ScrapeTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    background_tasks.add_task(run_scrape_task, task_id)
    return {"message": f"Task '{task.name}' triggered"}


@router.delete("/tasks/{task_id}")
async def delete_task(task_id: int, db: AsyncSession = Depends(get_db)):
    task = await db.get(ScrapeTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    await db.delete(task)
    await db.commit()
    return {"message": "deleted"}


@router.get("/accounts")
async def get_accounts():
    return {"accounts": list_accounts()}


@router.post("/accounts/import-cookies")
async def import_cookies(body: ImportCookiesRequest):
    cookies = parse_cookie_string(body.cookies_str)
    if not cookies:
        raise HTTPException(status_code=400, detail="No valid cookies parsed")

    save_cookies(cookies, body.account_name)
    return {"account": body.account_name, "cookies_count": len(cookies)}


@router.get("/categories")
async def list_categories(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Category).order_by(Category.name))
    return [
        {"id": c.id, "name": c.name, "description": c.description, "is_active": c.is_active}
        for c in result.scalars().all()
    ]


class CreateCategoryRequest(BaseModel):
    name: str
    description: str = ""
    keywords: str = ""


@router.post("/categories")
async def create_category(body: CreateCategoryRequest, db: AsyncSession = Depends(get_db)):
    cat = Category(name=body.name, description=body.description, keywords=body.keywords)
    db.add(cat)
    await db.commit()
    await db.refresh(cat)
    return {"id": cat.id, "name": cat.name}
