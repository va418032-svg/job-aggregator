from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.schemas import (
    RegionStats,
    SalaryStats,
    SkillSalary,
    SummaryStats,
    TimelinePoint,
    TopSkill,
)
from app.services import analytics

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("/summary", response_model=SummaryStats)
async def summary(session: AsyncSession = Depends(get_session)) -> SummaryStats:
    return await analytics.get_summary(session)


@router.get("/salaries", response_model=SalaryStats)
async def salaries(
    skill: str | None = Query(None, max_length=64),
    session: AsyncSession = Depends(get_session),
) -> SalaryStats:
    return await analytics.salary_stats(session, skill)


@router.get("/top-skills", response_model=list[TopSkill])
async def top_skills(
    limit: int = Query(20, ge=1, le=50),
    session: AsyncSession = Depends(get_session),
) -> list[TopSkill]:
    return await analytics.top_skills(session, limit)


@router.get("/salary-by-skill", response_model=list[SkillSalary])
async def salary_by_skill(
    limit: int = Query(10, ge=1, le=30),
    session: AsyncSession = Depends(get_session),
) -> list[SkillSalary]:
    return await analytics.salary_by_skill(session, limit)


@router.get("/by-region", response_model=list[RegionStats])
async def by_region(
    limit: int = Query(15, ge=1, le=50),
    session: AsyncSession = Depends(get_session),
) -> list[RegionStats]:
    return await analytics.stats_by_region(session, limit)


@router.get("/timeline", response_model=list[TimelinePoint])
async def timeline(
    days: int = Query(30, ge=1, le=365),
    session: AsyncSession = Depends(get_session),
) -> list[TimelinePoint]:
    return await analytics.timeline_stats(session, days)
