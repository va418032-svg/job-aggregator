from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ParseRun, Skill, Vacancy
from app.schemas import (
    RegionStats,
    SalaryStats,
    SkillSalary,
    SummaryStats,
    TimelinePoint,
    TopSkill,
)


def median(values: Iterable[float]) -> float | None:
    numbers = sorted(value for value in values if value is not None)
    if not numbers:
        return None
    middle = len(numbers) // 2
    if len(numbers) % 2:
        return float(numbers[middle])
    return (numbers[middle - 1] + numbers[middle]) / 2


def salary_midpoint(salary_from: int | None, salary_to: int | None) -> float | None:
    has_from = bool(salary_from and salary_from > 0)
    has_to = bool(salary_to and salary_to > 0)
    if has_from and has_to:
        return (salary_from + salary_to) / 2
    if has_from:
        return float(salary_from)
    if has_to:
        return float(salary_to)
    return None


async def salary_stats(session: AsyncSession, skill: str | None = None) -> SalaryStats:
    stmt = select(Vacancy.salary_from, Vacancy.salary_to)
    if skill:
        stmt = stmt.where(Vacancy.skills.any(Skill.name == skill))
    rows = (await session.execute(stmt)).all()

    from_values = [row.salary_from for row in rows if row.salary_from and row.salary_from > 0]
    to_values = [row.salary_to for row in rows if row.salary_to and row.salary_to > 0]
    midpoints = [
        value
        for row in rows
        if (value := salary_midpoint(row.salary_from, row.salary_to)) is not None
    ]
    return SalaryStats(
        skill=skill or "all",
        count=len(rows),
        median_from=median(from_values),
        median_to=median(to_values),
        median_mid=median(midpoints),
    )


async def top_skills(session: AsyncSession, limit: int = 20) -> list[TopSkill]:
    rows = (
        await session.execute(
            select(Skill.name, func.count(Vacancy.id).label("count"))
            .join(Skill.vacancies)
            .group_by(Skill.name)
            .order_by(func.count(Vacancy.id).desc(), Skill.name)
            .limit(limit)
        )
    ).all()
    return [TopSkill(name=name, count=count) for name, count in rows]


async def salary_by_skill(session: AsyncSession, limit: int = 10) -> list[SkillSalary]:
    skills = await top_skills(session, limit)
    names = [skill.name for skill in skills]
    if not names:
        return []

    rows = (
        await session.execute(
            select(Skill.name, Vacancy.salary_from, Vacancy.salary_to)
            .join(Skill.vacancies)
            .where(Skill.name.in_(names))
        )
    ).all()
    values: dict[str, list[float]] = defaultdict(list)
    for name, salary_from, salary_to in rows:
        value = salary_midpoint(salary_from, salary_to)
        if value is not None:
            values[name].append(value)

    return [
        SkillSalary(
            skill=skill.name,
            count=skill.count,
            median_salary=median(values.get(skill.name, [])),
        )
        for skill in skills
    ]


async def stats_by_region(session: AsyncSession, limit: int = 15) -> list[RegionStats]:
    rows = (
        await session.execute(
            select(Vacancy.region_name, Vacancy.salary_from, Vacancy.salary_to).where(
                Vacancy.region_name.is_not(None)
            )
        )
    ).all()
    counts: Counter[str] = Counter()
    values: dict[str, list[float]] = defaultdict(list)
    for region, salary_from, salary_to in rows:
        counts[region] += 1
        value = salary_midpoint(salary_from, salary_to)
        if value is not None:
            values[region].append(value)

    return [
        RegionStats(region=region, count=count, median_salary=median(values.get(region, [])))
        for region, count in counts.most_common(limit)
    ]


async def timeline_stats(session: AsyncSession, days: int = 30) -> list[TimelinePoint]:
    days = max(1, min(days, 365))
    max_date = await session.scalar(select(func.max(Vacancy.published_at)))
    if max_date is None:
        return []

    start = max_date - timedelta(days=days - 1)
    rows = (
        await session.execute(
            select(Vacancy.published_at, func.count(Vacancy.id))
            .where(Vacancy.published_at >= start)
            .group_by(Vacancy.published_at)
        )
    ).all()
    counts = {day: count for day, count in rows}
    points = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        points.append(TimelinePoint(date=day, count=counts.get(day, 0)))
    return points


async def overall_median_salary(session: AsyncSession) -> float | None:
    rows = (await session.execute(select(Vacancy.salary_from, Vacancy.salary_to))).all()
    return median(
        value
        for row in rows
        if (value := salary_midpoint(row.salary_from, row.salary_to)) is not None
    )


async def get_summary(session: AsyncSession) -> SummaryStats:
    total = int(await session.scalar(select(func.count(Vacancy.id))) or 0)
    companies = int(
        await session.scalar(select(func.count(func.distinct(Vacancy.company_name)))) or 0
    )
    regions = int(
        await session.scalar(
            select(func.count(func.distinct(Vacancy.region_name))).where(
                Vacancy.region_name.is_not(None)
            )
        )
        or 0
    )
    with_salary = int(
        await session.scalar(
            select(func.count(Vacancy.id)).where(
                or_(Vacancy.salary_from > 0, Vacancy.salary_to > 0)
            )
        )
        or 0
    )
    skills = int(await session.scalar(select(func.count(Skill.id))) or 0)
    last_run = await session.scalar(select(ParseRun).order_by(ParseRun.started_at.desc()).limit(1))
    return SummaryStats(
        total_vacancies=total,
        companies=companies,
        regions=regions,
        with_salary=with_salary,
        median_salary=await overall_median_salary(session),
        skills=skills,
        last_parse_at=(last_run.finished_at or last_run.started_at) if last_run else None,
        last_parse_status=last_run.status if last_run else None,
    )
