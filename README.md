# Job Aggregator

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.168-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

ETL-пайплайн, аналитический API и дашборд для IT-вакансий из открытых данных портала
[«Работа России»](https://trudvsem.ru).

Проект собирает вакансии по набору технологических запросов, нормализует их,
извлекает навыки, дедуплицирует записи и считает статистику: медианные зарплаты,
топ технологий, распределение по регионам и динамику публикаций.

![Дашборд](docs/dashboard.png)

<p align="center">
  <img src="docs/dashboard-charts.png" alt="Графики: топ навыков, распределение по регионам и медианные зарплаты" width="720">
</p>

## Что умеет

- собирает вакансии из официального открытого API;
- нормализует зарплаты, даты, регионы и компании;
- извлекает навыки из названия и описания (Python, Docker, PostgreSQL, 1С и др.);
- обновляет существующие записи по `(source, source_id)` без дублей;
- хранит историю запусков парсера и статистику по каждому запросу;
- отдаёт REST API с фильтрами, пагинацией и агрегациями;
- показывает дашборд с фильтрами и графиками на Chart.js;
- запускается локально на SQLite или в Docker Compose с PostgreSQL;
- имеет миграции Alembic и покрыт тестами.

## Стек

| Слой | Технологии |
| --- | --- |
| Backend | Python 3.12, FastAPI, Pydantic 2 |
| База данных | PostgreSQL 17 (production), SQLite (быстрый локальный старт) |
| ORM и миграции | SQLAlchemy 2.0 (async), Alembic |
| Сбор данных | httpx, tenacity (retry + exponential backoff) |
| Планировщик | APScheduler |
| Frontend | Jinja2, Chart.js, CSS |
| Тесты и качество | pytest, pytest-asyncio, respx, ruff |
| Инфраструктура | Docker, Docker Compose |

## Архитектура

```text
Trudvsem Open Data API
        │
        │  httpx + retry/backoff
        ▼
   Parser / Worker
        │  нормализация → извлечение навыков → upsert
        ▼
   PostgreSQL / SQLite
        │
        ├── FastAPI  /api/v1/vacancies, /api/v1/stats
        │
        └── Dashboard  Jinja2 + Chart.js
```

Код разделён на слои:

```text
app/
├── api/          # REST-роуты
├── services/     # парсер, аналитика, поиск, извлечение навыков
├── web/          # серверный дашборд
├── models.py     # SQLAlchemy-модели
├── schemas.py    # Pydantic-схемы
├── cli.py        # init-db / parse / stats
└── worker.py     # периодический запуск парсера
```

## Быстрый старт (SQLite)

```bash
uv sync
uv run python -m app.cli init-db
uv run python -m app.cli parse --limit 100
uv run uvicorn app.main:app --reload
```

Откройте:

- дашборд — <http://127.0.0.1:8000>;
- Swagger UI — <http://127.0.0.1:8000/docs>;
- health-check — <http://127.0.0.1:8000/health>.

Сбор можно ограничить конкретными запросами:

```bash
uv run python -m app.cli parse --queries "python,fastapi,postgresql" --limit 50
```

## Docker Compose (PostgreSQL)

```bash
docker compose up --build
```

Поднимутся:

- `db` — PostgreSQL 17 (порт `5434` на хосте, чтобы не конфликтовать с локальным Postgres);
- `migrate` — применяет миграции Alembic;
- `api` — FastAPI на <http://127.0.0.1:8000>;
- `worker` — сразу запускает первый сбор и дальше работает по расписанию.

Первый сбор занимает несколько минут: API отдаёт данные не мгновенно.

Остановить:

```bash
docker compose down
```

Удалить данные PostgreSQL:

```bash
docker compose down -v
```

## API

Базовый префикс: `/api/v1`.

| Метод | Endpoint | Описание |
| --- | --- | --- |
| GET | `/vacancies` | Список вакансий: `q`, `region`, `skill`, `salary_min`, `remote`, `page`, `limit`, `sort` |
| GET | `/vacancies/{id}` | Детальная карточка |
| GET | `/vacancies/{id}/similar` | Похожие вакансии по первому навыку |
| GET | `/stats/summary` | Сводные показатели |
| GET | `/stats/salaries?skill=Python` | Медианные зарплаты по навыку |
| GET | `/stats/top-skills?limit=20` | Топ навыков |
| GET | `/stats/salary-by-skill?limit=10` | Медианная зарплата по топ-навыкам |
| GET | `/stats/by-region?limit=15` | Распределение по регионам |
| GET | `/stats/timeline?days=30` | Динамика публикаций |
| GET | `/meta/regions` | Список регионов |
| GET | `/meta/skills` | Список навыков |

Примеры:

```bash
curl "http://127.0.0.1:8000/api/v1/vacancies?q=python&remote=true&limit=5"
curl "http://127.0.0.1:8000/api/v1/vacancies?skill=PostgreSQL&salary_min=100000"
curl "http://127.0.0.1:8000/api/v1/stats/salaries?skill=Python"
curl "http://127.0.0.1:8000/api/v1/stats/top-skills?limit=10"
```

Пример ответа `/stats/salaries?skill=Python`:

```json
{
  "skill": "Python",
  "count": 120,
  "median_from": 90000,
  "median_to": 150000,
  "median_mid": 120000
}
```

## Модель данных

```text
vacancies
  id, source, source_id, title, company_name, company_inn,
  region_code, region_name, salary_from, salary_to, currency,
  schedule, employment, experience, remote, url, description,
  published_at, modified_at, fetched_at, raw_json

skills
  id, name

vacancy_skills
  vacancy_id, skill_id

parse_runs
  id, source, status, started_at, finished_at,
  queries_total, failed, fetched, inserted, updated, skipped,
  error, details
```

Ключевые решения:

- `raw_json` хранит исходный объект API — данные можно переразобрать без повторного запроса;
- `parse_runs` фиксирует каждый запуск: сколько получено, вставлено, обновлено и какие запросы упали;
- уникальность `(source, source_id)` защищает от дублей при повторном сборе;
- навыки вынесены в отдельную таблицу, чтобы строить агрегации через SQL;
- `salary_from` / `salary_to` хранятся как числа, а медианы считаются по середине вилки.

## Как устроен парсер

1. Идёт по списку IT-запросов (`python`, `fastapi`, `devops`, `1с`, …).
2. Для каждого запроса получает страницу вакансий из API.
3. Нормализует зарплату, валюту, даты, регион и компанию.
4. Определяет удалённый формат по графику и описанию.
5. Извлекает навыки по словарю паттернов.
6. Делает upsert по `(source, source_id)`.
7. Сохраняет статистику запуска в `parse_runs`.

Повторные запросы к API выполняются с retry и exponential backoff. Ошибка одного
запроса не роняет весь сбор: запуск получает статус `partial`, а проблемный запрос
попадает в `details` и в поле `error`.

### Особенности источника

У открытого API «Работы России» есть ограничения, которые пришлось учесть:

- параметр `offset` на общем эндпоинте отдаёт `500` после первой страницы;
- фильтры `modifiedFrom` / `modifiedTo` на практике возвращают ошибку;
- текстовый поиск с `offset` после первой страницы возвращает пустой список.

Поэтому парсер собирает данные по многим точечным запросам и дедуплицирует результат,
а не пытается выкачать весь каталог через пагинацию. Это осознанное проектное решение,
а не обход ограничений: запросы идут с задержкой, без параллельных сотен соединений.

Изначально проект планировался на hh.ru, но их API отдаёт `403` для не-браузерных
клиентов с части сетей. Официальные открытые данные «Работы России» оказались
доступнее и лучше подходят для демонстрации ETL-пайплайна.

## Переменные окружения

Скопируйте `.env.example` в `.env` при необходимости.

| Переменная | По умолчанию | Назначение |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite+aiosqlite:///./data/jobs.db` | Подключение к БД |
| `CORS_ORIGINS` | `*` | Разрешённые origins |
| `PARSE_QUERIES` | список IT-запросов | Запросы через запятую |
| `PARSE_LIMIT` | `100` | Записей на запрос |
| `PARSE_INTERVAL_HOURS` | `6` | Интервал запуска worker |
| `HTTP_TIMEOUT` | `30` | Таймаут запроса к API |

Для PostgreSQL:

```env
DATABASE_URL=postgresql+psycopg://job_aggregator:job_aggregator@localhost:5434/job_aggregator
```

## Тесты и качество

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest -q
```

Что покрыто:

- нормализация вакансий и зарплат;
- извлечение навыков и определение удалённого формата;
- retry при `5xx` и обработка ошибок API;
- upsert и повторный запуск парсера;
- фильтры, пагинация и детальная карточка API;
- статистика: медианы, топ навыков, регионы, timeline;
- рендер дашборда и страницы вакансии.

Тесты можно прогнать на SQLite и на PostgreSQL. Для второго варианта поднимите
контейнер с базой, создайте тестовую БД, примените миграции и задайте `TEST_DATABASE_URL`:

```bash
docker compose up -d db
docker compose exec -T db createdb -U job_aggregator job_aggregator_test
export DATABASE_URL=postgresql+psycopg://job_aggregator:job_aggregator@localhost:5434/job_aggregator_test
export TEST_DATABASE_URL=$DATABASE_URL
uv run alembic upgrade head
uv run pytest -q
```

## Деплой

Вариант с Docker Compose подходит для VPS:

```bash
git clone https://github.com/va418032-svg/job-aggregator.git
cd job-aggregator
docker compose up -d --build
```

Для Render / Railway / Fly.io:

1. создайте managed PostgreSQL;
2. задайте `DATABASE_URL` и `CORS_ORIGINS`;
3. выполните `alembic upgrade head`;
4. запустите `uvicorn app.main:app --host 0.0.0.0 --port $PORT`;
5. отдельным процессом запустите `python -m app.worker`.

Для публичного демо не храните секреты в репозитории — только в переменных окружения.

## Что дальше

- добавить второй источник данных (например, hh.ru при доступности API);
- расширить словарь навыков и учитывать синонимы;
- добавить Telegram-бота с ежедневной подборкой;
- сделать экспорт в CSV;
- добавить кэширование статистики;
- подключить Sentry и структурные логи.

## Лицензия

MIT. Данные принадлежат порталу «Работа России»; проект не связан с порталом.
