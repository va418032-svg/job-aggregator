from __future__ import annotations

import asyncio
import logging
from collections.abc import Iterable
from datetime import UTC, date, datetime
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config import settings
from app.models import ParseRun, Skill, Vacancy, utcnow
from app.services.skills import extract_skills

logger = logging.getLogger(__name__)

TRUDVSEM_BASE_URL = "https://opendata.trudvsem.ru/api/v1"


class TrudvsemAPIError(RuntimeError):
    pass


class TrudvsemClient:
    def __init__(
        self,
        client: httpx.AsyncClient | None = None,
        base_url: str = TRUDVSEM_BASE_URL,
        timeout: float | None = None,
        retry_wait: float = 0.5,
        max_attempts: int = 3,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.retry_wait = retry_wait
        self.max_attempts = max_attempts
        self._client = client or httpx.AsyncClient(
            timeout=httpx.Timeout(timeout or settings.http_timeout),
            headers={
                "User-Agent": settings.user_agent,
                "Accept": "application/json",
            },
        )
        self._owns_client = client is None

    async def __aenter__(self) -> TrudvsemClient:
        return self

    async def __aexit__(self, *_exc_info) -> None:
        await self.close()

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def fetch_page(
        self,
        query: str,
        *,
        limit: int = 100,
        offset: int = 0,
        region_code: str | None = None,
    ) -> tuple[int, list[dict[str, Any]]]:
        limit = max(1, min(limit, 100))
        path = f"/vacancies/region/{region_code}" if region_code else "/vacancies"
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if query.strip():
            params["text"] = query.strip()

        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(self.max_attempts),
            wait=wait_exponential(multiplier=self.retry_wait, min=self.retry_wait, max=4),
            retry=retry_if_exception_type((httpx.HTTPError, TrudvsemAPIError, ValueError)),
            reraise=True,
        ):
            with attempt:
                response = await self._client.get(f"{self.base_url}{path}", params=params)
                if response.status_code in {429, 500, 502, 503, 504}:
                    raise TrudvsemAPIError(f"HTTP {response.status_code}")
                response.raise_for_status()

                payload = response.json()
                if str(payload.get("status", "200")) != "200":
                    raise TrudvsemAPIError(str(payload.get("meta") or payload)[:300])

                meta = payload.get("meta") or {}
                total = int(meta.get("total") or 0)
                vacancies = (payload.get("results") or {}).get("vacancies") or []
                return total, vacancies

        raise TrudvsemAPIError("unreachable")

    async def fetch_all(
        self,
        query: str,
        *,
        pages: int = 1,
        limit: int = 100,
        region_code: str | None = None,
    ) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        seen: set[str] = set()
        for page in range(max(1, pages)):
            try:
                _total, raw_items = await self.fetch_page(
                    query,
                    limit=limit,
                    offset=page * limit,
                    region_code=region_code,
                )
            except TrudvsemAPIError as exc:
                logger.warning("Pagination stopped for %r: %s", query, exc)
                break
            if not raw_items:
                break
            for raw in raw_items:
                vacancy = raw.get("vacancy") or raw
                source_id = str(vacancy.get("id") or "")
                if source_id and source_id not in seen:
                    seen.add(source_id)
                    items.append(raw)
            if len(raw_items) < limit:
                break
        return items


def _positive_int(value: Any) -> int | None:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def _parse_date(value: Any) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _parse_datetime(value: Any) -> datetime | None:
    if not value:
        return None
    text = str(value).strip()
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _clean(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _detect_remote(*texts: str | None) -> bool:
    haystack = " ".join(text.lower() for text in texts if text)
    markers = ("удален", "удалён", "дистанцион", "remote")
    return any(marker in haystack for marker in markers)


def _currency(value: Any) -> str:
    if not value:
        return "RUB"
    text = str(value).strip().lower()
    if "руб" in text or "rub" in text:
        return "RUB"
    if "доллар" in text or "usd" in text:
        return "USD"
    if "евро" in text or "eur" in text:
        return "EUR"
    return text.upper()[:8]


def _experience(value: Any) -> str | None:
    if not value:
        return None
    normalized = str(value).strip().lower()
    mapping = {
        "junior": "junior",
        "middle": "middle",
        "senior": "senior",
        "высококвалифицированный": "senior",
    }
    return mapping.get(normalized)


def parse_vacancy(raw: dict[str, Any]) -> dict[str, Any] | None:
    vacancy = raw.get("vacancy") if isinstance(raw.get("vacancy"), dict) else raw
    if not isinstance(vacancy, dict):
        return None

    source_id = _clean(vacancy.get("id"))
    title = _clean(vacancy.get("job-name")) or _clean(vacancy.get("title"))
    if not source_id or not title:
        return None

    company = vacancy.get("company") or {}
    region = vacancy.get("region") or {}
    requirement = vacancy.get("requirement") or {}

    salary_from = _positive_int(vacancy.get("salary_min"))
    salary_to = _positive_int(vacancy.get("salary_max"))
    if salary_from and salary_to and salary_to < salary_from:
        salary_from, salary_to = salary_to, salary_from

    description_parts = [
        _clean(vacancy.get("duty")),
        _clean(requirement.get("qualification")),
        _clean(requirement.get("education")),
        _clean(vacancy.get("requirements")),
    ]
    description = "\n\n".join(part for part in description_parts if part) or None

    published_at = _parse_date(vacancy.get("creation-date"))
    modified_at = _parse_datetime(vacancy.get("date_modify"))
    if published_at is None and modified_at is not None:
        published_at = modified_at.date()

    url = _clean(vacancy.get("vac_url"))
    if not url:
        url = f"https://trudvsem.ru/vacancy/card/{source_id}"

    schedule = _clean(vacancy.get("schedule"))
    company_name = _clean(company.get("name")) or "Не указана"

    return {
        "source": "trudvsem",
        "source_id": source_id,
        "title": title[:512],
        "company_name": company_name[:512],
        "company_inn": _clean(company.get("inn")),
        "region_code": _clean(region.get("region_code")),
        "region_name": _clean(region.get("name")),
        "salary_from": salary_from,
        "salary_to": salary_to,
        "currency": _currency(vacancy.get("currency")),
        "schedule": schedule[:160] if schedule else None,
        "employment": _clean(vacancy.get("employment")),
        "experience": _experience(vacancy.get("qualification")),
        "remote": _detect_remote(schedule, description),
        "url": url[:1024],
        "description": description,
        "published_at": published_at,
        "modified_at": modified_at,
        "raw_json": vacancy,
        "skills": extract_skills(f"{title}\n{description or ''}"),
    }


def _apply_vacancy(
    session: AsyncSession,
    data: dict[str, Any],
    existing: Vacancy | None,
    skills: dict[str, Skill],
) -> tuple[str, Vacancy]:
    payload = {key: value for key, value in data.items() if key != "skills"}
    skill_names = data.get("skills") or []

    skill_objects: list[Skill] = []
    for name in skill_names:
        skill = skills.get(name)
        if skill is None:
            skill = Skill(name=name)
            session.add(skill)
            skills[name] = skill
        skill_objects.append(skill)

    if existing is None:
        vacancy = Vacancy(**payload)
        session.add(vacancy)
        action = "inserted"
    else:
        vacancy = existing
        for key, value in payload.items():
            setattr(vacancy, key, value)
        action = "updated"

    vacancy.skills = skill_objects
    return action, vacancy


async def run_parse(
    session: AsyncSession,
    queries: Iterable[str],
    *,
    limit: int = 100,
    delay: float = 0.3,
    client: TrudvsemClient | None = None,
) -> ParseRun:
    query_list = [query.strip() for query in queries if query.strip()]
    run = ParseRun(
        source="trudvsem",
        status="running",
        queries_total=len(query_list),
        details={"queries": []},
    )
    session.add(run)
    await session.commit()
    run_id = run.id

    api = client or TrudvsemClient()
    owns_client = client is None
    skills = {skill.name: skill for skill in (await session.scalars(select(Skill))).all()}
    errors: list[str] = []

    try:
        for query in query_list:
            try:
                total, raw_items = await api.fetch_page(query, limit=limit)
                entry: dict[str, Any] = {
                    "query": query,
                    "total_available": total,
                    "fetched": len(raw_items),
                    "inserted": 0,
                    "updated": 0,
                    "skipped": 0,
                    "error": None,
                }
                run.fetched += len(raw_items)

                parsed = [parse_vacancy(raw) for raw in raw_items]
                parsed = [item for item in parsed if item is not None]
                entry["skipped"] = len(raw_items) - len(parsed)
                run.skipped += entry["skipped"]

                source_ids = [item["source_id"] for item in parsed]
                existing_map: dict[str, Vacancy] = {}
                if source_ids:
                    existing_rows = await session.scalars(
                        select(Vacancy).where(
                            Vacancy.source == "trudvsem",
                            Vacancy.source_id.in_(source_ids),
                        )
                    )
                    existing_map = {vacancy.source_id: vacancy for vacancy in existing_rows}

                for item in parsed:
                    action, vacancy = _apply_vacancy(
                        session,
                        item,
                        existing_map.get(item["source_id"]),
                        skills,
                    )
                    existing_map[item["source_id"]] = vacancy
                    if action == "inserted":
                        entry["inserted"] += 1
                        run.inserted += 1
                    else:
                        entry["updated"] += 1
                        run.updated += 1

                await session.commit()
            except Exception as exc:
                await session.rollback()
                refreshed = await session.get(ParseRun, run_id)
                if refreshed is None:
                    raise
                run = refreshed
                error_text = f"{query}: {exc}"
                errors.append(error_text)
                run.failed += 1
                entry = {
                    "query": query,
                    "fetched": 0,
                    "inserted": 0,
                    "updated": 0,
                    "skipped": 0,
                    "error": str(exc)[:300],
                }
                logger.exception("Failed to parse query %r", query)

            run.details = {
                **(run.details or {}),
                "queries": [*((run.details or {}).get("queries") or []), entry],
            }
            await session.commit()
            logger.info(
                "Parsed %r: fetched=%s inserted=%s updated=%s skipped=%s",
                query,
                entry["fetched"],
                entry["inserted"],
                entry["updated"],
                entry["skipped"],
            )
            if delay:
                await asyncio.sleep(delay)
    finally:
        if owns_client:
            await api.close()

    run.finished_at = utcnow()
    if run.failed == 0:
        run.status = "success"
    elif run.inserted + run.updated > 0:
        run.status = "partial"
    else:
        run.status = "failed"
    run.error = "; ".join(errors)[:2000] if errors else None
    await session.commit()
    await session.refresh(run)
    return run
