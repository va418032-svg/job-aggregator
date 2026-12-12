import re

SKILL_PATTERNS: dict[str, tuple[str, ...]] = {
    "Python": (r"\bpython\b", r"\bпитон\b"),
    "Django": (r"\bdjango\b",),
    "FastAPI": (r"\bfastapi\b", r"\bfast api\b"),
    "Flask": (r"\bflask\b",),
    "Java": (r"\bjava\b",),
    "Spring": (r"\bspring\b",),
    "JavaScript": (r"\bjavascript\b", r"\bjs\b"),
    "TypeScript": (r"\btypescript\b",),
    "React": (r"\breact(?:js)?\b",),
    "Vue": (r"\bvue(?:js)?\b",),
    "Angular": (r"\bangular\b",),
    "Node.js": (r"\bnode\.?js\b", r"\bnodejs\b"),
    "PHP": (r"\bphp\b",),
    "Laravel": (r"\blaravel\b",),
    "C++": (r"c\+\+",),
    "C#": (r"c#",),
    ".NET": (r"\.net\b", r"\bdotnet\b"),
    "Go": (r"\bgolang\b", r"\bgo-разработчик\b", r"\bgo developer\b"),
    "Rust": (r"\brust\b",),
    "SQL": (r"\bsql\b",),
    "PostgreSQL": (r"\bpostgres(?:ql)?\b",),
    "MySQL": (r"\bmysql\b",),
    "MongoDB": (r"\bmongo(?:db)?\b",),
    "Redis": (r"\bredis\b",),
    "Docker": (r"\bdocker\b",),
    "Kubernetes": (r"\bkubernetes\b", r"\bk8s\b"),
    "Linux": (r"\blinux\b",),
    "Git": (r"\bgit\b",),
    "CI/CD": (r"\bci/cd\b", r"\bci cd\b", r"continuous integration"),
    "DevOps": (r"\bdevops\b",),
    "Machine Learning": (r"machine learning", r"машинное обучение", r"\bml\b"),
    "Data Science": (r"data science", r"data scientist", r"дата-сайентист"),
    "Data Analytics": (r"аналитик данных", r"аналитика данных", r"data analyst"),
    "Pandas": (r"\bpandas\b",),
    "NumPy": (r"\bnumpy\b",),
    "Airflow": (r"\bairflow\b",),
    "Spark": (r"\bspark\b",),
    "Kafka": (r"\bkafka\b",),
    "Android": (r"\bandroid\b",),
    "iOS": (r"\bios\b",),
    "Swift": (r"\bswift\b",),
    "Kotlin": (r"\bkotlin\b",),
    "1С": (r"\b1с\b", r"\b1c\b"),
    "QA": (r"\bqa\b", r"тестировщ", r"тестирован"),
    "Selenium": (r"\bselenium\b",),
    "Pytest": (r"\bpytest\b",),
    "REST": (r"\brest\b", r"rest api"),
    "GraphQL": (r"\bgraphql\b",),
    "HTML": (r"\bhtml\b",),
    "CSS": (r"\bcss\b",),
    "Системное администрирование": (
        r"системный администратор",
        r"системное администрирование",
        r"\bsysadmin\b",
        r"сисадмин",
    ),
}

_COMPILED = {
    name: re.compile("|".join(patterns), re.IGNORECASE) for name, patterns in SKILL_PATTERNS.items()
}


def extract_skills(text: str | None) -> list[str]:
    if not text:
        return []
    return [name for name, pattern in _COMPILED.items() if pattern.search(text)]
