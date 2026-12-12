import asyncio
import logging
from datetime import UTC, datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.config import settings
from app.db import SessionLocal, init_db
from app.services.parser import run_parse

logger = logging.getLogger(__name__)


async def parse_job() -> None:
    try:
        async with SessionLocal() as session:
            run = await run_parse(session, settings.query_list, limit=settings.parse_limit)
            logger.info(
                "Scheduled parse finished: status=%s fetched=%s inserted=%s updated=%s failed=%s",
                run.status,
                run.fetched,
                run.inserted,
                run.updated,
                run.failed,
            )
    except Exception:
        logger.exception("Scheduled parse failed")


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    await init_db()

    scheduler = AsyncIOScheduler(timezone="UTC")
    scheduler.add_job(
        parse_job,
        "interval",
        hours=settings.parse_interval_hours,
        next_run_time=datetime.now(UTC),
        id="parse-vacancies",
        max_instances=1,
        coalesce=True,
    )
    scheduler.start()
    logger.info("Worker started, interval=%s hours", settings.parse_interval_hours)

    try:
        await asyncio.Event().wait()
    finally:
        scheduler.shutdown(wait=False)


if __name__ == "__main__":
    asyncio.run(main())
