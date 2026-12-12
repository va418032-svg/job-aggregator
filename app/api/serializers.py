from app.models import Vacancy
from app.schemas import VacancyDetail, VacancyOut


def vacancy_to_out(vacancy: Vacancy) -> VacancyOut:
    return VacancyOut(
        id=vacancy.id,
        title=vacancy.title,
        company_name=vacancy.company_name,
        region_name=vacancy.region_name,
        salary_from=vacancy.salary_from,
        salary_to=vacancy.salary_to,
        currency=vacancy.currency,
        remote=vacancy.remote,
        published_at=vacancy.published_at,
        url=vacancy.url,
        skills=[skill.name for skill in vacancy.skills],
    )


def vacancy_to_detail(vacancy: Vacancy) -> VacancyDetail:
    base = vacancy_to_out(vacancy)
    return VacancyDetail(
        **base.model_dump(),
        description=vacancy.description,
        schedule=vacancy.schedule,
        employment=vacancy.employment,
        experience=vacancy.experience,
        source=vacancy.source,
        source_id=vacancy.source_id,
    )
