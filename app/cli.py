import argparse
import asyncio
import logging

from sqlalchemy import func, select

from app.config import settings
from app.db import SessionLocal, init_db
from app.models import ParseRun, Skill, Vacancy
from app.services.analytics import get_summary, top_skills
from app.services.parser import run_parse


def _configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


async def _init_db() -> None:
    await init_db()
    print("Database schema is ready.")


async def _parse(args: argparse.Namespace) -> int:
    await init_db()
    queries = (
        [query.strip() for query in args.queries.split(",") if query.strip()]
        if args.queries
        else settings.query_list
    )
    async with SessionLocal() as session:
        run = await run_parse(
            session,
            queries,
            limit=args.limit,
            delay=args.delay,
        )
        print(
            "Parse finished: "
            f"status={run.status} "
            f"fetched={run.fetched} "
            f"inserted={run.inserted} "
            f"updated={run.updated} "
            f"skipped={run.skipped} "
            f"failed_queries={run.failed}"
        )
        if run.error:
            print(f"Errors: {run.error}")
    return 0 if run.status != "failed" else 1


async def _stats() -> None:
    await init_db()
    async with SessionLocal() as session:
        summary = await get_summary(session)
        skills = await top_skills(session, 10)
        total = int(await session.scalar(select(func.count(Vacancy.id))) or 0)
        skill_count = int(await session.scalar(select(func.count(Skill.id))) or 0)
        last_runs = (
            await session.scalars(select(ParseRun).order_by(ParseRun.started_at.desc()).limit(3))
        ).all()

    print(f"Vacancies: {total}")
    print(f"Skills: {skill_count}")
    print(f"Companies: {summary.companies}")
    print(f"Regions: {summary.regions}")
    print(f"With salary: {summary.with_salary}")
    print(f"Median salary: {summary.median_salary}")
    print("Top skills: " + ", ".join(f"{item.name} ({item.count})" for item in skills))
    for run in last_runs:
        print(
            f"Run #{run.id}: {run.status} "
            f"fetched={run.fetched} inserted={run.inserted} "
            f"updated={run.updated} failed={run.failed}"
        )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="job-aggregator")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("init-db", help="Create database tables")

    parse = subparsers.add_parser("parse", help="Fetch vacancies and update the database")
    parse.add_argument("--queries", default="", help="Comma-separated search queries")
    parse.add_argument("--limit", type=int, default=settings.parse_limit)
    parse.add_argument("--delay", type=float, default=0.3)

    subparsers.add_parser("stats", help="Print database statistics")
    return parser


def main() -> None:
    _configure_logging()
    args = _build_parser().parse_args()
    if args.command == "init-db":
        asyncio.run(_init_db())
    elif args.command == "parse":
        raise SystemExit(asyncio.run(_parse(args)))
    elif args.command == "stats":
        asyncio.run(_stats())


if __name__ == "__main__":
    main()
