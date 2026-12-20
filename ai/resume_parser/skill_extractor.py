"""Maintained skill taxonomy and phrase-based NLP skill extractor."""

from __future__ import annotations

import re
from typing import Any

SKILL_EXTRACTOR_VERSION = "skill-extractor-v1.2"

# Canonical skill -> (category, aliases)
SKILL_TAXONOMY: dict[str, tuple[str, tuple[str, ...]]] = {
    # Programming Languages
    "Python": ("Programming", ("python", "python3", "py")),
    "Java": ("Programming", ("java", "core java", "java 17", "java 21")),
    "JavaScript": ("Programming", ("javascript", "js", "ecmascript", "es6")),
    "TypeScript": ("Programming", ("typescript", "ts")),
    "C": ("Programming", ("c programming", "ansi c")),
    "C++": ("Programming", ("c++", "cpp")),
    "C#": ("Programming", ("c#", "csharp", "c-sharp")),
    "Go": ("Programming", ("golang", "go lang")),
    "Rust": ("Programming", ("rust",)),
    "SQL": ("Programming", ("sql", "structured query language")),
    "R": ("Programming", ("r programming", "rstudio")),
    "Kotlin": ("Programming", ("kotlin",)),
    "Swift": ("Programming", ("swift",)),
    "PHP": ("Programming", ("php",)),
    "Bash": ("Programming", ("bash", "shell scripting", "shell script")),
    # Web & Backend
    "HTML": ("Web Development", ("html", "html5")),
    "CSS": ("Web Development", ("css", "css3")),
    "React": ("Web Development", ("react", "reactjs", "react.js")),
    "Angular": ("Web Development", ("angular", "angularjs")),
    "Vue.js": ("Web Development", ("vue", "vuejs", "vue.js")),
    "Next.js": ("Web Development", ("nextjs", "next.js")),
    "Node.js": ("Web Development", ("node", "nodejs", "node.js")),
    "Express.js": ("Web Development", ("express", "expressjs", "express.js")),
    "Flask": ("Web Development", ("flask",)),
    "Django": ("Web Development", ("django",)),
    "FastAPI": ("Web Development", ("fastapi",)),
    "Spring Boot": ("Web Development", ("spring boot", "springboot", "spring framework")),
    "REST APIs": ("Web Development", ("rest api", "rest apis", "restful api", "restful apis", "restful")),
    "GraphQL": ("Web Development", ("graphql",)),
    "Tailwind CSS": ("Web Development", ("tailwind", "tailwindcss", "tailwind css")),
    "Bootstrap": ("Web Development", ("bootstrap",)),
    # Databases
    "MySQL": ("Databases", ("mysql",)),
    "PostgreSQL": ("Databases", ("postgresql", "postgres")),
    "SQLite": ("Databases", ("sqlite", "sqlite3")),
    "MongoDB": ("Databases", ("mongodb", "mongo")),
    "Redis": ("Databases", ("redis",)),
    "Firebase": ("Databases", ("firebase", "firestore")),
    "Oracle DB": ("Databases", ("oracle db", "oracle database", "pl/sql")),
    # Data Science & AI/ML
    "Machine Learning": ("Data & AI", ("machine learning", "ml")),
    "Deep Learning": ("Data & AI", ("deep learning", "dl", "neural networks")),
    "NLP": ("Data & AI", ("nlp", "natural language processing", "text mining")),
    "Computer Vision": ("Data & AI", ("computer vision", "opencv")),
    "Scikit-learn": ("Data & AI", ("scikit-learn", "sklearn", "scikit learn")),
    "TensorFlow": ("Data & AI", ("tensorflow", "tf")),
    "PyTorch": ("Data & AI", ("pytorch",)),
    "Pandas": ("Data & AI", ("pandas",)),
    "NumPy": ("Data & AI", ("numpy",)),
    "Matplotlib": ("Data & AI", ("matplotlib",)),
    "Seaborn": ("Data & AI", ("seaborn",)),
    "Data Analysis": ("Data & AI", ("data analysis", "data analytics", "eda", "exploratory data analysis")),
    "Data Visualization": ("Data & AI", ("data visualization", "power bi", "powerbi", "tableau", "chart.js")),
    "Statistics": ("Data & AI", ("statistics", "statistical analysis", "probability")),
    "Excel": ("Data & AI", ("excel", "microsoft excel", "ms excel")),
    "Power BI": ("Data & AI", ("power bi", "powerbi")),
    "Tableau": ("Data & AI", ("tableau",)),
    "TF-IDF": ("Data & AI", ("tf-idf", "tfidf")),
    "LLMs": ("Data & AI", ("llm", "llms", "large language model", "generative ai", "genai")),
    # Cloud & DevOps
    "Git": ("Cloud & DevOps", ("git", "github", "gitlab", "version control")),
    "Docker": ("Cloud & DevOps", ("docker", "containers", "containerization")),
    "Kubernetes": ("Cloud & DevOps", ("kubernetes", "k8s")),
    "AWS": ("Cloud & DevOps", ("aws", "amazon web services", "ec2", "s3", "lambda")),
    "Azure": ("Cloud & DevOps", ("azure", "microsoft azure")),
    "GCP": ("Cloud & DevOps", ("gcp", "google cloud", "google cloud platform")),
    "Linux": ("Cloud & DevOps", ("linux", "ubuntu", "unix")),
    "CI/CD": ("Cloud & DevOps", ("ci/cd", "cicd", "github actions", "jenkins")),
    "Terraform": ("Cloud & DevOps", ("terraform",)),
    # Core CS & Engineering
    "Data Structures": ("Core CS", ("data structures", "dsa", "data structures and algorithms")),
    "Algorithms": ("Core CS", ("algorithms", "algorithm design")),
    "OOP": ("Core CS", ("oop", "oops", "object-oriented programming", "object oriented programming")),
    "DBMS": ("Core CS", ("dbms", "database management", "relational databases")),
    "Operating Systems": ("Core CS", ("operating systems", "operating system")),
    "Computer Networks": ("Core CS", ("computer networks", "networking", "tcp/ip", "http")),
    "System Design": ("Core CS", ("system design", "microservices", "distributed systems")),
    "Software Testing": ("Core CS", ("software testing", "unit testing", "pytest", "selenium", "jest", "junit")),
    "Embedded Systems": ("Core CS", ("embedded systems", "microcontrollers", "arduino", "stm32", "esp32")),
    "VLSI": ("Core CS", ("vlsi", "verilog", "vhdl", "fpga")),
    "MATLAB": ("Core CS", ("matlab", "simulink")),
    "CAD": ("Core CS", ("autocad", "solidworks", "catia", "ansys")),
    "Cybersecurity": ("Core CS", ("cybersecurity", "information security", "owasp", "penetration testing")),
    "Agile": ("Core CS", ("agile", "scrum", "kanban")),
    # Mobile
    "Android": ("Mobile", ("android", "android studio")),
    "Flutter": ("Mobile", ("flutter", "dart")),
    "React Native": ("Mobile", ("react native",)),
    # Professional / Soft Skills
    "Communication": ("Professional", ("communication", "written communication", "verbal communication", "presentation")),
    "Problem Solving": ("Professional", ("problem solving", "problem-solving", "analytical thinking")),
    "Teamwork": ("Professional", ("teamwork", "collaboration", "team player")),
    "Leadership": ("Professional", ("leadership", "team lead", "mentoring")),
    "Time Management": ("Professional", ("time management", "prioritization")),
}

_ALIAS_TO_CANONICAL: dict[str, str] = {}
for canonical, (_, aliases) in SKILL_TAXONOMY.items():
    _ALIAS_TO_CANONICAL[canonical.lower()] = canonical
    for alias in aliases:
        _ALIAS_TO_CANONICAL[alias.lower()] = canonical


def _build_pattern(term: str) -> re.Pattern[str]:
    """Build boundary-aware regex pattern that handles symbols like C++, C#, .js, CI/CD."""
    escaped = re.escape(term)
    return re.compile(rf"(?<![A-Za-z0-9_]){escaped}(?![A-Za-z0-9_])", flags=re.IGNORECASE)


_COMPILED_PATTERNS: list[tuple[str, str, str, re.Pattern[str]]] = []
for _canonical, (_category, _aliases) in SKILL_TAXONOMY.items():
    all_terms = sorted(set((_canonical.lower(),) + _aliases), key=len, reverse=True)
    for _term in all_terms:
        # Skip single-letter ambiguous aliases like 'c', 'r', 'py', 'ts', 'ml' from loose raw-text match
        # except when explicitly normalized via normalize_skill_name()
        if len(_term) <= 2 and _term not in {"go", "c#", "ml", "dl", "js", "ai"}:
            continue
        _COMPILED_PATTERNS.append((_canonical, _category, _term, _build_pattern(_term)))


def normalize_skill_name(raw_skill: str) -> str:
    """Map a user-supplied skill or alias to its canonical name when recognized."""
    cleaned = re.sub(r"\s+", " ", (raw_skill or "").strip())
    if not cleaned:
        return ""
    return _ALIAS_TO_CANONICAL.get(cleaned.lower(), cleaned)


def get_skill_category(skill_name: str) -> str:
    canonical = normalize_skill_name(skill_name)
    entry = SKILL_TAXONOMY.get(canonical)
    return entry[0] if entry else "Other"


def extract_skills(text: str) -> dict[str, Any]:
    """Extract normalized technical and professional skills from resume/profile text."""
    if not text or not text.strip():
        return {
            "skills": [],
            "skill_details": [],
            "categories": {},
            "extractor_version": SKILL_EXTRACTOR_VERSION,
        }

    found: dict[str, dict[str, Any]] = {}
    for canonical, category, term, pattern in _COMPILED_PATTERNS:
        matches = pattern.findall(text)
        if not matches:
            continue
        # Special guard: 'ml' or 'js' must be uppercase or in a technical list to avoid false positives
        if term == "ml":
            if not re.search(r"\bML\b", text) and not re.search(r"[,;/|]\s*ml\b", text, re.I):
                continue
        if term == "js":
            if not re.search(r"\bJS\b", text) and not re.search(r"\.js\b", text, re.I):
                continue
        if term == "go":
            # Avoid matching common English verb "go"
            if not re.search(r"\b(?:Go|Golang)\b", text) or not re.search(
                r"(?:Skills|Languages|Stack|Tech|Backend|Built with|Using).*?\bGo\b", text, re.I
            ):
                continue

        if canonical not in found:
            found[canonical] = {
                "name": canonical,
                "category": category,
                "mentions": 0,
                "matched_terms": [],
            }
        found[canonical]["mentions"] += len(matches)
        if term not in found[canonical]["matched_terms"]:
            found[canonical]["matched_terms"].append(term)

    # Also detect standalone uppercase C language inside skill-list style contexts
    if "C" not in found and re.search(r"(?:^|[,;/|\n:\-])\s*C\s*(?:,|;|/|\||\band\b|\n)", text):
        found["C"] = {
            "name": "C",
            "category": "Programming",
            "mentions": 1,
            "matched_terms": ["C"],
        }

    details = sorted(found.values(), key=lambda item: (-item["mentions"], item["category"], item["name"]))
    categories: dict[str, list[str]] = {}
    for item in details:
        categories.setdefault(item["category"], []).append(item["name"])

    return {
        "skills": [item["name"] for item in details],
        "skill_details": details,
        "categories": categories,
        "extractor_version": SKILL_EXTRACTOR_VERSION,
    }


def list_supported_skills() -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = {}
    for name, (category, _) in SKILL_TAXONOMY.items():
        grouped.setdefault(category, []).append(name)
    return {cat: sorted(items) for cat, items in sorted(grouped.items())}
