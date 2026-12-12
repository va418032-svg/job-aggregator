from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.serializers import vacancy_to_detail, vacancy_to_out
from app.db import get_session
from app.schemas import VacancyDetail, VacancyOut, VacancyPage
from app.services.vacancies import VacancyFilters, get_vacancy, search_vacancies

router = APIRouter(prefix="/vacancies", tags=["vacancies"])


@router.get("", response_model=VacancyPage)
async def list_vacancies(
    q: str | None = Query(None, max_length=200),
    region: str | None = Query(None, max_length=160),
    skill: str | None = Query(None, max_length=64),
    salary_min: int | None = Query(None, ge=0),
    remote: bool | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    sort: Literal["date_desc", "salary_desc"] = "date_desc",
    session: AsyncSession = Depends(get_session),
) -> VacancyPage:
    filters = VacancyFilters(
        q=q,
        region=region,
        skill=skill,
        salary_min=salary_min,
        remote=remote,
        page=page,
        limit=limit,
        sort=sort,
    )
    items, total = await search_vacancies(session, filters)
    pages = (total + limit - 1) // limit if total else 0
    return VacancyPage(
        items=[vacancy_to_out(vacancy) for vacancy in items],
        total=total,
        page=page,
        limit=limit,
        pages=pages,
    )


@router.get("/{vacancy_id}", response_model=VacancyDetail)
async def vacancy_detail(
    vacancy_id: int,
    session: AsyncSession = Depends(get_session),
) -> VacancyDetail:
    vacancy = await get_vacancy(session, vacancy_id)
    if vacancy is None:
        raise HTTPException(status_code=404, detail="vacancy not found")
    return vacancy_to_detail(vacancy)


@router.get("/{vacancy_id}/similar", response_model=list[VacancyOut])
async def similar_vacancies(
    vacancy_id: int,
    limit: int = Query(5, ge=1, le=20),
    session: AsyncSession = Depends(get_session),
) -> list[VacancyOut]:
    vacancy = await get_vacancy(session, vacancy_id)
    if vacancy is None:
        raise HTTPException(status_code=404, detail="vacancy not found")
    skill = vacancy.skills[0].name if vacancy.skills else None
    filters = VacancyFilters(skill=skill, limit=limit + 1, sort="date_desc")
    items, _total = await search_vacancies(session, filters)
    return [vacancy_to_out(item) for item in items if item.id != vacancy_id][:limit]
