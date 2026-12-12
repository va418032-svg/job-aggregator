from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.services import analytics
from app.services.vacancies import (
    VacancyFilters,
    distinct_regions,
    distinct_skills,
    get_vacancy,
    search_vacancies,
)
from app.web.templating import templates

router = APIRouter(tags=["web"])
PAGE_SIZE = 20


def _parse_int(value: str | None) -> int | None:
    if value is None or not value.strip():
        return None
    try:
        return max(0, int(value))
    except ValueError:
        return None


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


@router.get("/", response_class=HTMLResponse)
async def dashboard(
    request: Request,
    q: str | None = None,
    region: str | None = None,
    skill: str | None = None,
    salary_min: str | None = None,
    remote: str | None = None,
    page: int = 1,
    session: AsyncSession = Depends(get_session),
) -> HTMLResponse:
    page = max(1, page)
    remote_filter = True if remote in {"true", "on", "1"} else None
    filters = VacancyFilters(
        q=_clean(q),
        region=_clean(region),
        skill=_clean(skill),
        salary_min=_parse_int(salary_min),
        remote=remote_filter,
        page=page,
        limit=PAGE_SIZE,
    )

    items, total = await search_vacancies(session, filters)
    summary = await analytics.get_summary(session)
    skills = await analytics.top_skills(session, 10)
    skill_salaries = await analytics.salary_by_skill(session, 8)
    region_stats = await analytics.stats_by_region(session, 10)
    timeline = await analytics.timeline_stats(session, 30)
    region_options = await distinct_regions(session)
    skill_options = await distinct_skills(session)

    pages = (total + PAGE_SIZE - 1) // PAGE_SIZE if total else 0
    chart_data = {
        "top_skills": {
            "labels": [item.name for item in skills],
            "values": [item.count for item in skills],
        },
        "salary_by_skill": {
            "labels": [item.skill for item in skill_salaries],
            "values": [
                round(item.median_salary) if item.median_salary is not None else None
                for item in skill_salaries
            ],
        },
        "timeline": {
            "labels": [point.date.strftime("%d.%m") for point in timeline],
            "values": [point.count for point in timeline],
        },
        "regions": {
            "labels": [item.region for item in region_stats],
            "values": [item.count for item in region_stats],
        },
    }

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "vacancies": items,
            "summary": summary,
            "filters": filters,
            "region_options": region_options,
            "skill_options": skill_options,
            "page": page,
            "pages": pages,
            "total": total,
            "chart_data": chart_data,
        },
    )


@router.get("/vacancies/{vacancy_id}", response_class=HTMLResponse)
async def vacancy_detail(
    request: Request,
    vacancy_id: int,
    session: AsyncSession = Depends(get_session),
) -> HTMLResponse:
    vacancy = await get_vacancy(session, vacancy_id)
    if vacancy is None:
        return templates.TemplateResponse(
            request=request,
            name="404.html",
            context={"message": "Вакансия не найдена или уже удалена."},
            status_code=404,
        )
    return templates.TemplateResponse(
        request=request,
        name="vacancy.html",
        context={"vacancy": vacancy},
    )
