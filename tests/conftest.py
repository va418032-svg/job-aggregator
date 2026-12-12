import os

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite://")
os.environ.setdefault("DEBUG", "false")

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app import models  # noqa: F401
from app.db import Base, get_session
from app.main import app
from app.models import Skill, Vacancy, utcnow

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "sqlite+aiosqlite://")


@pytest_asyncio.fixture
async def engine():
    kwargs = {}
    if TEST_DATABASE_URL.startswith("sqlite"):
        kwargs = {
            "connect_args": {"check_same_thread": False},
            "poolclass": StaticPool,
        }
    test_engine = create_async_engine(TEST_DATABASE_URL, **kwargs)
    async with test_engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)
    yield test_engine
    await test_engine.dispose()


@pytest_asyncio.fixture
async def session(engine):
    maker = async_sessionmaker(engine, expire_on_commit=False)
    async with maker() as db_session:
        yield db_session
        await db_session.rollback()


@pytest_asyncio.fixture
async def client(session):
    async def override_get_session():
        yield session

    app.dependency_overrides[get_session] = override_get_session
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def seeded(session):
    from datetime import date

    python = Skill(name="Python")
    django = Skill(name="Django")
    sql = Skill(name="SQL")
    java = Skill(name="Java")

    first = Vacancy(
        source="trudvsem",
        source_id="vacancy-1",
        title="Python-разработчик",
        company_name="Acme",
        region_name="Москва",
        salary_from=100000,
        salary_to=150000,
        currency="RUB",
        remote=True,
        url="https://example.com/vacancy-1",
        description="Разработка на Python и Django. SQL, PostgreSQL.",
        published_at=date(2026, 12, 1),
        fetched_at=utcnow(),
        raw_json={},
        skills=[python, django, sql],
    )
    second = Vacancy(
        source="trudvsem",
        source_id="vacancy-2",
        title="Java-разработчик",
        company_name="Beta",
        region_name="Санкт-Петербург",
        salary_from=200000,
        salary_to=None,
        currency="RUB",
        remote=False,
        url="https://example.com/vacancy-2",
        description="Java и Spring.",
        published_at=date(2026, 12, 2),
        fetched_at=utcnow(),
        raw_json={},
        skills=[java],
    )
    session.add_all([python, django, sql, java, first, second])
    await session.commit()
    return {"first_id": first.id, "second_id": second.id}
