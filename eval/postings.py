"""20 synthetic postings (10 ES / 10 EN) for the eval stub. Replace/extend with real, anonymized LATAM postings."""
# (lang, title, must-have requirements, nice-to-have)
RAW = [
    ("es", "Desarrollador Backend Senior", ["5+ años de experiencia con Python y FastAPI", "Conocimiento de PostgreSQL y Docker", "Experiencia con AWS", "Inglés avanzado"], ["Kubernetes", "Terraform"]),
    ("es", "Ingeniero de Datos", ["3 años de experiencia con Python, SQL y ETL", "Manejo de Airflow o Spark", "Experiencia con Power BI o Tableau"], ["GCP", "Machine Learning"]),
    ("es", "Desarrollador Full Stack", ["Experiencia con React y Node.js", "Conocimiento de MySQL o MongoDB", "Git y metodologías ágiles"], ["TypeScript", "Docker"]),
    ("es", "Líder Técnico", ["7 años de experiencia en desarrollo de software", "Liderazgo de equipos y gestión de stakeholders", "Microservicios y APIs REST", "Cloud AWS o Azure"], ["Kubernetes"]),
    ("es", "Analista de Datos", ["Excel avanzado y SQL", "Power BI", "Análisis de datos y comunicación efectiva"], ["Python"]),
    ("es", "Ingeniero DevOps", ["Docker y Kubernetes", "CI/CD y Linux", "Terraform y AWS", "2 años de experiencia"], ["Python", "Azure"]),
    ("es", "Gerente de Proyectos TI", ["Gestión de proyectos y metodologías ágiles (Scrum)", "Liderazgo y negociación", "Presupuestos y stakeholders"], ["Jira", "SAP"]),
    ("es", "Desarrollador Frontend", ["React y JavaScript", "Experiencia en UX y Figma", "Pruebas automatizadas"], ["TypeScript", "Angular"]),
    ("es", "Ingeniero de Machine Learning", ["Python y machine learning", "Spark o Airflow", "SQL y análisis de datos", "Docker"], ["AWS", "GCP"]),
    ("es", "Desarrollador Java", ["4 años con Java y Spring", "APIs REST y microservicios", "PostgreSQL", "Git y CI/CD"], ["Docker", "Kubernetes"]),
    ("en", "Senior Backend Engineer", ["5+ years of experience with Python and FastAPI", "Strong PostgreSQL and SQL skills", "Docker and AWS", "REST APIs and microservices"], ["Kubernetes", "Terraform"]),
    ("en", "Data Engineer", ["Python, SQL and ETL pipelines", "Airflow or Spark", "Power BI or Tableau dashboards"], ["GCP", "Machine Learning"]),
    ("en", "Full Stack Developer", ["React and Node.js", "MySQL or MongoDB", "Git, agile and testing"], ["TypeScript", "Docker"]),
    ("en", "Engineering Manager", ["8+ years in software, leadership of teams", "Stakeholder management and negotiation", "Agile, budgeting and project management"], ["AWS", "Microservices"]),
    ("en", "Business Intelligence Analyst", ["Excel and SQL", "Power BI or Tableau", "Data analysis and communication skills"], ["Python", "ETL"]),
    ("en", "DevOps Engineer", ["Docker, Kubernetes, Terraform", "CI/CD and Linux", "AWS or Azure", "3 years of experience"], ["Python", "Cybersecurity"]),
    ("en", "Product Manager", ["Product management and roadmap ownership", "Agile, Jira, stakeholder management", "Data analysis and SQL"], ["Figma", "UX"]),
    ("en", "Frontend Engineer", ["React, JavaScript and TypeScript", "UX sensibility, Figma", "Testing"], ["Angular", "Vue"]),
    ("en", "Machine Learning Engineer", ["Python and machine learning", "Spark, Airflow", "SQL, Docker, AWS"], ["GCP", "Kubernetes"]),
    ("en", "Java Developer", ["4 years with Java and Spring", "REST APIs and microservices", "PostgreSQL and Git", "CI/CD"], ["Docker", "AWS"]),
]


def render(lang: str, title: str, must: list[str], nice: list[str]) -> str:
    h = ("Requisitos:", "Deseable:", "Ofrecemos:", "Beneficios y buen ambiente.") if lang == "es" else ("Requirements:", "Nice to have:", "We offer:", "Benefits and a great team.")
    intro = "Buscamos talento para nuestro equipo en LATAM." if lang == "es" else "We are looking for talent to join our LATAM team."
    return "\n".join([title, intro, h[0], *[f"- {m}" for m in must], h[1], *[f"- Experiencia en {n}" if lang == "es" else f"- Experience with {n}" for n in nice], h[2], f"- {h[3]}"])


POSTINGS = [{"id": i + 1, "lang": r[0], "text": render(*r)} for i, r in enumerate(RAW)]
