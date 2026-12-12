import json
from datetime import date, datetime

from fastapi.templating import Jinja2Templates
from markupsafe import Markup

from app.config import BASE_DIR

templates = Jinja2Templates(directory=BASE_DIR / "templates")


def format_number(value: int | float | None) -> str:
    if value is None:
        return "—"
    return f"{value:,.0f}".replace(",", " ")


def format_salary(vacancy) -> str:
    salary_from = vacancy.salary_from
    salary_to = vacancy.salary_to
    if not salary_from and not salary_to:
        return "не указана"
    if salary_from and salary_to:
        return f"{format_number(salary_from)} – {format_number(salary_to)} ₽"
    if salary_from:
        return f"от {format_number(salary_from)} ₽"
    return f"до {format_number(salary_to)} ₽"


def format_date(value: date | datetime | None) -> str:
    if value is None:
        return "—"
    return value.strftime("%d.%m.%Y")


def format_datetime(value: datetime | None) -> str:
    if value is None:
        return "—"
    if value.tzinfo is not None:
        value = value.astimezone()
    return value.strftime("%d.%m.%Y %H:%M")


def to_json(value) -> Markup:
    return Markup(json.dumps(value, ensure_ascii=False))


templates.env.filters["number"] = format_number
templates.env.filters["salary"] = format_salary
templates.env.filters["date_ru"] = format_date
templates.env.filters["datetime_ru"] = format_datetime
templates.env.filters["tojson"] = to_json
