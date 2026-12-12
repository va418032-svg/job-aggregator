import copy
from datetime import UTC, date, datetime

import httpx
import pytest
import respx

from app.services.parser import TrudvsemAPIError, TrudvsemClient, parse_vacancy, run_parse

RAW_VACANCY = {
    "vacancy": {
        "id": "vacancy-1",
        "job-name": "Python-разработчик",
        "region": {"region_code": "7700000000000", "name": "Город Москва"},
        "company": {"name": "ООО Тест", "inn": "7701234567"},
        "salary_min": 100000,
        "salary_max": 150000,
        "salary": "от 100000 до 150000",
        "currency": "«РУБ.»",
        "creation-date": "2026-12-01",
        "date_modify": "2026-12-02T10:00:00+0300",
        "vac_url": "https://trudvsem.ru/vacancy/card/7701234567/vacancy-1",
        "schedule": "Удаленная работа",
        "qualification": "middle",
        "duty": "Разработка на Python, Django и PostgreSQL. Docker, Git.",
        "requirement": {
            "education": "Высшее",
            "qualification": "Требования: опыт от 3 лет",
        },
    }
}


def test_parse_vacancy_normalizes_fields():
    parsed = parse_vacancy(copy.deepcopy(RAW_VACANCY))

    assert parsed is not None
    assert parsed["source"] == "trudvsem"
    assert parsed["source_id"] == "vacancy-1"
    assert parsed["title"] == "Python-разработчик"
    assert parsed["company_name"] == "ООО Тест"
    assert parsed["region_name"] == "Город Москва"
    assert parsed["salary_from"] == 100000
    assert parsed["salary_to"] == 150000
    assert parsed["currency"] == "RUB"
    assert parsed["remote"] is True
    assert parsed["experience"] == "middle"
    assert parsed["published_at"] == date(2026, 12, 1)
    assert parsed["modified_at"] == datetime(2026, 12, 2, 7, 0, tzinfo=UTC)
    assert {"Python", "Django", "PostgreSQL", "Docker", "Git"} <= set(parsed["skills"])


def test_parse_vacancy_without_salary_and_remote():
    raw = copy.deepcopy(RAW_VACANCY)
    raw["vacancy"]["salary_min"] = 0
    raw["vacancy"]["salary_max"] = 0
    raw["vacancy"]["schedule"] = "Полный рабочий день"
    raw["vacancy"]["duty"] = "Офисная работа."

    parsed = parse_vacancy(raw)

    assert parsed is not None
    assert parsed["salary_from"] is None
    assert parsed["salary_to"] is None
    assert parsed["remote"] is False


def test_parse_vacancy_swaps_broken_salary_range():
    raw = copy.deepcopy(RAW_VACANCY)
    raw["vacancy"]["salary_min"] = 200000
    raw["vacancy"]["salary_max"] = 100000

    parsed = parse_vacancy(raw)

    assert parsed is not None
    assert parsed["salary_from"] == 100000
    assert parsed["salary_to"] == 200000


def test_parse_vacancy_requires_id_and_title():
    assert parse_vacancy({"vacancy": {"id": "1"}}) is None
    assert parse_vacancy({"vacancy": {"job-name": "Python"}}) is None


@respx.mock
async def test_client_fetch_page():
    route = respx.get(
        "https://opendata.trudvsem.ru/api/v1/vacancies",
        params={"limit": 10, "offset": 0, "text": "python"},
    ).mock(
        return_value=httpx.Response(
            200,
            json={
                "status": "200",
                "meta": {"total": 1},
                "results": {"vacancies": [RAW_VACANCY]},
            },
        )
    )

    async with TrudvsemClient() as client:
        total, items = await client.fetch_page("python", limit=10)

    assert route.called
    assert total == 1
    assert items[0]["vacancy"]["id"] == "vacancy-1"


@respx.mock
async def test_client_retries_server_error():
    route = respx.get(
        "https://opendata.trudvsem.ru/api/v1/vacancies",
        params={"limit": 10, "offset": 0, "text": "python"},
    ).mock(
        side_effect=[
            httpx.Response(500),
            httpx.Response(
                200,
                json={
                    "status": "200",
                    "meta": {"total": 1},
                    "results": {"vacancies": [RAW_VACANCY]},
                },
            ),
        ]
    )

    async with TrudvsemClient(retry_wait=0.01, max_attempts=2) as client:
        total, items = await client.fetch_page("python", limit=10)

    assert route.call_count == 2
    assert total == 1
    assert len(items) == 1


class FakeClient:
    def __init__(self, items):
        self.items = items
        self.calls = 0

    async def fetch_page(self, query, **_kwargs):
        self.calls += 1
        return len(self.items), copy.deepcopy(self.items)


async def test_run_parse_upserts_vacancy(session):
    client = FakeClient([RAW_VACANCY])

    first_run = await run_parse(session, ["python"], limit=10, delay=0, client=client)
    assert first_run.status == "success"
    assert first_run.fetched == 1
    assert first_run.inserted == 1
    assert first_run.skipped == 0

    updated_raw = copy.deepcopy(RAW_VACANCY)
    updated_raw["vacancy"]["job-name"] = "Senior Python-разработчик"
    second_client = FakeClient([updated_raw])
    second_run = await run_parse(session, ["python"], limit=10, delay=0, client=second_client)

    assert second_run.status == "success"
    assert second_run.updated == 1
    assert second_run.inserted == 0

    from sqlalchemy import select

    from app.models import Vacancy

    vacancies = (await session.scalars(select(Vacancy))).all()
    assert len(vacancies) == 1
    assert vacancies[0].title == "Senior Python-разработчик"
    assert {skill.name for skill in vacancies[0].skills} >= {"Python", "Django"}


async def test_run_parse_handles_query_error(session):
    class BrokenClient:
        async def fetch_page(self, query, **_kwargs):
            raise RuntimeError("api is down")

    run = await run_parse(session, ["python"], limit=10, delay=0, client=BrokenClient())

    assert run.status == "failed"
    assert run.failed == 1
    assert "api is down" in (run.error or "")


async def test_client_rejects_invalid_payload():
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json={"status": "500", "meta": {"error": "boom"}})
        )
    ) as http_client:
        client = TrudvsemClient(client=http_client, retry_wait=0.01, max_attempts=2)
        with pytest.raises(TrudvsemAPIError, match="boom"):
            await client.fetch_page("python")
