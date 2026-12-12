from datetime import date

from app.services.analytics import (
    get_summary,
    median,
    salary_midpoint,
    salary_stats,
    stats_by_region,
    timeline_stats,
    top_skills,
)


def test_median():
    assert median([]) is None
    assert median([10]) == 10
    assert median([3, 1, 2]) == 2
    assert median([1, 2, 3, 4]) == 2.5


def test_salary_midpoint():
    assert salary_midpoint(None, None) is None
    assert salary_midpoint(0, 0) is None
    assert salary_midpoint(100000, None) == 100000
    assert salary_midpoint(None, 150000) == 150000
    assert salary_midpoint(100000, 150000) == 125000


async def test_summary_and_stats(session, seeded):
    summary = await get_summary(session)

    assert summary.total_vacancies == 2
    assert summary.companies == 2
    assert summary.regions == 2
    assert summary.with_salary == 2
    assert summary.median_salary == 162500


async def test_salary_stats_for_skill(session, seeded):
    stats = await salary_stats(session, "Python")

    assert stats.skill == "Python"
    assert stats.count == 1
    assert stats.median_from == 100000
    assert stats.median_to == 150000
    assert stats.median_mid == 125000


async def test_top_skills_and_regions(session, seeded):
    skills = await top_skills(session, 10)
    assert {skill.name for skill in skills} == {"Python", "Django", "SQL", "Java"}

    regions = await stats_by_region(session, 10)
    assert {region.region for region in regions} == {"Москва", "Санкт-Петербург"}


async def test_timeline_uses_latest_publication_date(session, seeded):
    points = await timeline_stats(session, 2)

    assert [point.date for point in points] == [date(2026, 12, 1), date(2026, 12, 2)]
    assert [point.count for point in points] == [1, 1]
