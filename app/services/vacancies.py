from dataclasses import dataclass

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Skill, Vacancy


@dataclass(slots=True)
class VacancyFilters:
    q: str | None = None
    region: str | None = None
    skill: str | None = None
    salary_min: int | None = None
    remote: bool | None = None
    page: int = 1
    limit: int = 20
    sort: str = "date_desc"


def _conditions(filters: VacancyFilters) -> list:
    conditions = []
    if filters.q:
        pattern = f"%{filters.q.strip()}%"
        conditions.append(
            or_(
                Vacancy.title.ilike(pattern),
                Vacancy.company_name.ilike(pattern),
                Vacancy.description.ilike(pattern),
            )
        )
    if filters.region:
        conditions.append(Vacancy.region_name == filters.region)
    if filters.skill:
        conditions.append(Vacancy.skills.any(Skill.name == filters.skill))
    if filters.salary_min is not None:
        conditions.append(
            or_(
                Vacancy.salary_from >= filters.salary_min,
                Vacancy.salary_to >= filters.salary_min,
            )
        )
    if filters.remote is True:
        conditions.append(Vacancy.remote.is_(True))
    return conditions


async def search_vacancies(
    session: AsyncSession,
    filters: VacancyFilters,
) -> tuple[list[Vacancy], int]:
    page = max(1, filters.page)
    limit = max(1, min(filters.limit, 100))
    conditions = _conditions(filters)

    stmt = select(Vacancy)
    count_stmt = select(func.count(Vacancy.id)).select_from(Vacancy)
    if conditions:
        stmt = stmt.where(*conditions)
        count_stmt = count_stmt.where(*conditions)

    if filters.sort == "salary_desc":
        salary = func.coalesce(Vacancy.salary_to, Vacancy.salary_from)
        stmt = stmt.order_by(salary.desc().nulls_last(), Vacancy.id.desc())
    else:
        stmt = stmt.order_by(Vacancy.published_at.desc().nulls_last(), Vacancy.id.desc())

    stmt = stmt.offset((page - 1) * limit).limit(limit)
    items = list((await session.scalars(stmt)).all())
    total = int(await session.scalar(count_stmt) or 0)
    return items, total


async def get_vacancy(session: AsyncSession, vacancy_id: int) -> Vacancy | None:
    return await session.get(Vacancy, vacancy_id)


async def distinct_regions(session: AsyncSession) -> list[str]:
    rows = await session.scalars(
        select(Vacancy.region_name)
        .where(Vacancy.region_name.is_not(None))
        .distinct()
        .order_by(Vacancy.region_name)
    )
    return list(rows.all())


async def distinct_skills(session: AsyncSession) -> list[str]:
    rows = await session.scalars(
        select(Skill.name).where(Skill.vacancies.any()).order_by(Skill.name)
    )
    return list(rows.all())
