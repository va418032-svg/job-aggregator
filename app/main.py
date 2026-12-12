from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.api import health, meta, stats, vacancies
from app.config import BASE_DIR, settings
from app.db import dispose_db
from app.web import routes as web_routes

DESCRIPTION = """
ETL-пайплайн и аналитический API для IT-вакансий из открытых данных портала
«Работа России». Проект собирает вакансии по набору технологических запросов,
нормализует их, извлекает навыки и считает статистику по зарплатам и регионам.
""".strip()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    await dispose_db()


def create_app() -> FastAPI:
    application = FastAPI(
        title=settings.app_name,
        version=__version__,
        description=DESCRIPTION,
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.mount(
        "/static",
        StaticFiles(directory=BASE_DIR / "static"),
        name="static",
    )

    application.include_router(health.router)
    application.include_router(vacancies.router, prefix="/api/v1")
    application.include_router(stats.router, prefix="/api/v1")
    application.include_router(meta.router, prefix="/api/v1")
    application.include_router(web_routes.router)
    return application


app = create_app()
