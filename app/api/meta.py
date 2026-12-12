from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.services.vacancies import distinct_regions, distinct_skills

router = APIRouter(prefix="/meta", tags=["meta"])


@router.get("/regions", response_model=list[str])
async def regions(session: AsyncSession = Depends(get_session)) -> list[str]:
    return await distinct_regions(session)


@router.get("/skills", response_model=list[str])
async def skills(session: AsyncSession = Depends(get_session)) -> list[str]:
    return await distinct_skills(session)
