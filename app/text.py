"""Text utilities: accent folding, skill lexicon (EN/ES aliases), language detection."""
from __future__ import annotations

import re
import unicodedata
from collections import Counter


def fold(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


# canonical -> aliases (folded). Canonical is what we display.
_LEX: dict[str, list[str]] = {
    "Python": ["python"],
    "JavaScript": ["javascript", "js"],
    "TypeScript": ["typescript"],
    "React": ["react", "react.js", "reactjs"],
    "Angular": ["angular"],
    "Vue": ["vue", "vue.js"],
    "Node.js": ["node.js", "nodejs", "node js"],
    "Java": ["java"],
    "C#": ["c#"],
    ".NET": [".net", "dotnet"],
    "PHP": ["php"],
    "Go": ["golang"],
    "Django": ["django"],
    "FastAPI": ["fastapi"],
    "Flask": ["flask"],
    "Spring": ["spring", "spring boot"],
    "SQL": ["sql"],
    "PostgreSQL": ["postgresql", "postgres"],
    "MySQL": ["mysql"],
    "MongoDB": ["mongodb", "mongo"],
    "Redis": ["redis"],
    "AWS": ["aws", "amazon web services"],
    "Azure": ["azure"],
    "GCP": ["gcp", "google cloud"],
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes", "k8s"],
    "Terraform": ["terraform"],
    "Linux": ["linux"],
    "Git": ["git", "github", "gitlab"],
    "CI/CD": ["ci/cd", "cicd", "ci-cd", "integracion continua", "continuous integration"],
    "REST APIs": ["api rest", "apis rest", "restful", "rest api", "rest apis"],
    "Microservices": ["microservices", "microservicios"],
    "Agile": ["agile", "agil", "agiles", "metodologias agiles", "scrum", "kanban"],
    "Testing": ["testing", "pruebas automatizadas", "qa", "unit tests", "pruebas unitarias", "pytest"],
    "DevOps": ["devops"],
    "Machine Learning": ["machine learning", "aprendizaje automatico", "ml"],
    "Data Analysis": ["data analysis", "analisis de datos", "analitica de datos", "data analytics"],
    "Power BI": ["power bi", "powerbi"],
    "Tableau": ["tableau"],
    "Excel": ["excel"],
    "ETL": ["etl"],
    "Airflow": ["airflow"],
    "Spark": ["spark", "pyspark"],
    "SAP": ["sap"],
    "Salesforce": ["salesforce"],
    "Figma": ["figma"],
    "UX": ["ux", "experiencia de usuario", "user experience"],
    "Jira": ["jira"],
    "Project Management": ["project management", "gestion de proyectos", "administracion de proyectos", "pmo"],
    "Product Management": ["product management", "gestion de producto", "roadmap"],
    "Leadership": ["leadership", "liderazgo", "liderar", "lead teams", "liderar equipos"],
    "Communication": ["communication skills", "comunicacion efectiva", "comunicacion", "comunicacion asertiva"],
    "Teamwork": ["teamwork", "trabajo en equipo"],
    "Negotiation": ["negotiation", "negociacion"],
    "Stakeholder Management": ["stakeholder", "stakeholders", "partes interesadas"],
    "Sales": ["sales", "ventas"],
    "Marketing": ["marketing", "mercadotecnia"],
    "SEO": ["seo"],
    "Customer Service": ["customer service", "atencion al cliente", "servicio al cliente"],
    "Accounting": ["accounting", "contabilidad"],
    "Finance": ["finance", "finanzas"],
    "Budgeting": ["budget", "budgeting", "presupuesto", "presupuestos"],
    "English": ["english", "ingles"],
    "Spanish": ["spanish", "espanol"],
    "Portuguese": ["portuguese", "portugues"],
    "Cybersecurity": ["cybersecurity", "ciberseguridad", "seguridad informatica"],
    "Cloud": ["cloud", "nube"],
}

# Groups of related skills: used to cite "related experience" for gaps.
RELATED_GROUPS: list[set[str]] = [
    {"SQL", "PostgreSQL", "MySQL", "MongoDB", "Redis", "ETL"},
    {"AWS", "Azure", "GCP", "Cloud", "Terraform"},
    {"React", "Angular", "Vue", "JavaScript", "TypeScript"},
    {"Python", "Django", "FastAPI", "Flask"},
    {"Java", "Spring", "C#", ".NET", "PHP", "Go"},
    {"Docker", "Kubernetes", "DevOps", "CI/CD", "Linux", "Terraform"},
    {"Agile", "Project Management", "Product Management", "Jira"},
    {"Power BI", "Tableau", "Excel", "Data Analysis", "SQL"},
    {"Machine Learning", "Data Analysis", "Python", "Spark", "Airflow", "ETL"},
    {"Leadership", "Stakeholder Management", "Communication", "Teamwork", "Negotiation"},
    {"Sales", "Marketing", "SEO", "Customer Service", "Salesforce"},
    {"Accounting", "Finance", "Budgeting", "SAP", "Excel"},
    {"REST APIs", "Microservices", "Node.js", "FastAPI", "Spring", "Django"},
    {"Testing", "DevOps", "CI/CD"},
]

_PATTERNS: list[tuple[str, re.Pattern]] = []
for canon, aliases in _LEX.items():
    alts = "|".join(re.escape(a) for a in sorted(set(aliases + [fold(canon)]), key=len, reverse=True))
    _PATTERNS.append((canon, re.compile(rf"(?<![a-z0-9])(?:{alts})(?![a-z0-9])")))


def find_skills(text: str) -> Counter:
    """Canonical skill -> occurrence count."""
    f = fold(text)
    c: Counter = Counter()
    for canon, pat in _PATTERNS:
        n = len(pat.findall(f))
        if n:
            c[canon] = n
    return c


def related_to(skill: str) -> set[str]:
    out: set[str] = set()
    for g in RELATED_GROUPS:
        if skill in g:
            out |= g
    out.discard(skill)
    return out


ES_STOP = set("""de la el en y a los las del se por con para un una que es al lo como mas o su sus
experiencia anos ano trabajo equipo empresa buscamos requisitos nuestro nuestra tu te si no ser tener
conocimiento conocimientos manejo area desarrollo sobre entre sin este esta estos estas""".split())
EN_STOP = set("""the of and to in a for with on is are as be an or our we you your will at by from that this
experience years year work team company looking requirements skills knowledge ability strong using use
including""".split())

_WORD = re.compile(r"[a-z0-9]+")


def detect_lang(text: str) -> str:
    words = _WORD.findall(fold(text))
    es_hits = sum(1 for w in words if w in {"de", "la", "el", "en", "los", "las", "con", "para", "una", "que", "del", "se", "por", "experiencia", "anos", "requisitos"})
    en_hits = sum(1 for w in words if w in {"the", "and", "of", "to", "with", "for", "you", "our", "we", "will", "experience", "years", "requirements", "is", "are"})
    return "es" if es_hits >= en_hits else "en"


def content_tokens(text: str) -> set[str]:
    stop = ES_STOP | EN_STOP
    return {w for w in _WORD.findall(fold(text)) if len(w) > 3 and w not in stop and not w.isdigit()}
