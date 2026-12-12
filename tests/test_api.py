async def test_health(client):
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


async def test_list_vacancies(client, seeded):
    response = await client.get("/api/v1/vacancies")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 2
    assert payload["pages"] == 1
    assert len(payload["items"]) == 2


async def test_filter_by_query(client, seeded):
    response = await client.get("/api/v1/vacancies", params={"q": "python"})

    payload = response.json()
    assert payload["total"] == 1
    assert payload["items"][0]["title"] == "Python-разработчик"


async def test_filter_by_skill(client, seeded):
    response = await client.get("/api/v1/vacancies", params={"skill": "Java"})

    payload = response.json()
    assert payload["total"] == 1
    assert payload["items"][0]["title"] == "Java-разработчик"


async def test_filter_by_salary_and_remote(client, seeded):
    salary_response = await client.get("/api/v1/vacancies", params={"salary_min": 180000})
    remote_response = await client.get("/api/v1/vacancies", params={"remote": "true"})

    assert salary_response.json()["total"] == 1
    assert salary_response.json()["items"][0]["title"] == "Java-разработчик"
    assert remote_response.json()["total"] == 1
    assert remote_response.json()["items"][0]["title"] == "Python-разработчик"


async def test_filter_by_region(client, seeded):
    response = await client.get("/api/v1/vacancies", params={"region": "Москва"})

    payload = response.json()
    assert payload["total"] == 1
    assert payload["items"][0]["region_name"] == "Москва"


async def test_pagination(client, seeded):
    first = await client.get("/api/v1/vacancies", params={"limit": 1, "page": 1})
    second = await client.get("/api/v1/vacancies", params={"limit": 1, "page": 2})

    assert first.json()["pages"] == 2
    assert len(first.json()["items"]) == 1
    assert len(second.json()["items"]) == 1
    assert first.json()["items"][0]["id"] != second.json()["items"][0]["id"]


async def test_vacancy_detail(client, seeded):
    response = await client.get(f"/api/v1/vacancies/{seeded['first_id']}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["title"] == "Python-разработчик"
    assert "Django" in payload["skills"]
    assert payload["description"]


async def test_vacancy_detail_not_found(client, seeded):
    response = await client.get("/api/v1/vacancies/999999")

    assert response.status_code == 404


async def test_similar_vacancies(client, seeded):
    response = await client.get(f"/api/v1/vacancies/{seeded['second_id']}/similar")

    assert response.status_code == 200
    assert isinstance(response.json(), list)


async def test_stats_endpoints(client, seeded):
    summary = await client.get("/api/v1/stats/summary")
    salaries = await client.get("/api/v1/stats/salaries", params={"skill": "Python"})
    skills = await client.get("/api/v1/stats/top-skills")
    by_region = await client.get("/api/v1/stats/by-region")
    timeline = await client.get("/api/v1/stats/timeline", params={"days": 2})

    assert summary.json()["total_vacancies"] == 2
    assert salaries.json()["median_mid"] == 125000
    assert {item["name"] for item in skills.json()} == {"Python", "Django", "SQL", "Java"}
    assert len(by_region.json()) == 2
    assert len(timeline.json()) == 2


async def test_meta_endpoints(client, seeded):
    regions = await client.get("/api/v1/meta/regions")
    skills = await client.get("/api/v1/meta/skills")

    assert set(regions.json()) == {"Москва", "Санкт-Петербург"}
    assert set(skills.json()) == {"Python", "Django", "SQL", "Java"}


async def test_dashboard(client, seeded):
    response = await client.get("/")

    assert response.status_code == 200
    assert "Аналитика IT-вакансий" in response.text
    assert "Python-разработчик" in response.text


async def test_dashboard_filters(client, seeded):
    response = await client.get("/", params={"q": "Java"})

    assert response.status_code == 200
    assert "Java-разработчик" in response.text
    assert "Python-разработчик" not in response.text


async def test_vacancy_page(client, seeded):
    response = await client.get(f"/vacancies/{seeded['first_id']}")

    assert response.status_code == 200
    assert "Python-разработчик" in response.text
    assert "Django" in response.text


async def test_vacancy_page_not_found(client, seeded):
    response = await client.get("/vacancies/999999")

    assert response.status_code == 404
    assert "не найдена" in response.text
