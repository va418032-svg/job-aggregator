from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class HealthStatus(BaseModel):
    status: str
    app: str
    version: str
    database: str


class VacancyOut(BaseModel):
    id: int
    title: str
    company_name: str
    region_name: str | None
    salary_from: int | None
    salary_to: int | None
    currency: str
    remote: bool
    published_at: date | None
    url: str
    skills: list[str] = Field(default_factory=list)


class VacancyDetail(VacancyOut):
    description: str | None
    schedule: str | None
    employment: str | None
    experience: str | None
    source: str
    source_id: str


class VacancyPage(BaseModel):
    items: list[VacancyOut]
    total: int
    page: int
    limit: int
    pages: int


class SalaryStats(BaseModel):
    skill: str
    count: int
    median_from: float | None
    median_to: float | None
    median_mid: float | None


class TopSkill(BaseModel):
    name: str
    count: int


class SkillSalary(BaseModel):
    skill: str
    count: int
    median_salary: float | None


class RegionStats(BaseModel):
    region: str
    count: int
    median_salary: float | None


class TimelinePoint(BaseModel):
    date: date
    count: int


class SummaryStats(BaseModel):
    total_vacancies: int
    companies: int
    regions: int
    with_salary: int
    median_salary: float | None
    skills: int
    last_parse_at: datetime | None
    last_parse_status: str | None

    model_config = ConfigDict(from_attributes=True)
