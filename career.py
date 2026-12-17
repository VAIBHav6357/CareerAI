"""Explainable, deterministic career intelligence. No external model/API calls."""

import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

SKILL_ALIASES = {
    "python": ["python"],
    "java": ["java"],
    "c": ["c"],
    "c++": ["c++", "cpp"],
    "c#": ["c#", "c sharp"],
    "javascript": ["javascript", "js"],
    "typescript": ["typescript", "ts"],
    "html": ["html", "html5"],
    "css": ["css", "css3", "tailwind css", "bootstrap"],
    "react": ["react", "react.js", "reactjs"],
    "next.js": ["next.js", "nextjs"],
    "node.js": ["node.js", "nodejs", "node js"],
    "express": ["express.js", "expressjs", "express"],
    "flask": ["flask"],
    "django": ["django"],
    "fastapi": ["fastapi"],
    "spring boot": ["spring boot", "springboot"],
    "sql": ["sql", "mysql", "postgresql", "postgres", "sqlite", "sql server"],
    "mysql": ["mysql"],
    "postgresql": ["postgresql", "postgres"],
    "sqlite": ["sqlite"],
    "mongodb": ["mongodb", "mongo db"],
    "redis": ["redis"],
    "rest api": ["rest api", "restful", "rest apis", "restful api"],
    "graphql": ["graphql"],
    "git": ["git", "github", "gitlab"],
    "github": ["github"],
    "docker": ["docker", "containerization"],
    "kubernetes": ["kubernetes", "k8s"],
    "linux": ["linux", "ubuntu", "bash"],
    "aws": ["aws", "amazon web services"],
    "azure": ["azure"],
    "gcp": ["gcp", "google cloud"],
    "ci/cd": [
        "ci/cd",
        "ci cd",
        "continuous integration",
        "continuous delivery",
        "github actions",
        "jenkins",
    ],
    "terraform": ["terraform", "infrastructure as code"],
    "monitoring": ["monitoring", "prometheus", "grafana", "datadog"],
    "nginx": ["nginx"],
    "networking": ["networking", "computer networks", "tcp/ip", "dns"],
    "operating systems": ["operating systems", "operating system"],
    "data structures": ["data structures", "dsa"],
    "algorithms": ["algorithms", "algorithm", "dsa"],
    "oop": ["oop", "object oriented programming", "object-oriented programming"],
    "machine learning": ["machine learning"],
    "deep learning": ["deep learning"],
    "artificial intelligence": ["artificial intelligence", "ai"],
    "nlp": ["nlp", "natural language processing"],
    "pandas": ["pandas"],
    "numpy": ["numpy"],
    "scikit-learn": ["scikit-learn", "scikit learn", "sklearn"],
    "tensorflow": ["tensorflow"],
    "pytorch": ["pytorch"],
    "statistics": ["statistics", "statistical analysis"],
    "data analysis": ["data analysis", "data analytics", "exploratory data analysis", "eda"],
    "data visualization": ["data visualization", "matplotlib", "seaborn", "tableau"],
    "power bi": ["power bi", "powerbi"],
    "excel": ["excel", "spreadsheets"],
    "testing": ["testing", "unit tests", "unit testing", "pytest", "jest", "junit"],
    "system design": ["system design", "software architecture"],
    "figma": ["figma"],
    "ui/ux": ["ui/ux", "ux design", "user experience"],
}
SKILLS = list(SKILL_ALIASES)


def contains(text, phrase):
    return bool(
        re.search(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9+#])", text, re.IGNORECASE)
    )


def extract_skills(text):
    normalized = re.sub(r"\s+", " ", text.lower())
    return sorted(
        skill
        for skill, aliases in SKILL_ALIASES.items()
        if any(contains(normalized, alias) for alias in aliases)
    )


def job(title, category, required, description, project):
    return {
        "title": title,
        "category": category,
        "required": required.split("|"),
        "description": description,
        "project": project,
    }


JOBS = [
    job(
        "Python Developer",
        "Software engineering",
        "python|flask|sql|rest api|git|testing|data structures",
        "Build backend web services and REST APIs, automate workflows and write maintainable Python code with database integration.",
        "Build a Flask task management API with SQLite, authentication and unit tests.",
    ),
    job(
        "Frontend Developer",
        "Web development",
        "html|css|javascript|react|typescript|git|rest api|testing",
        "Design accessible responsive web interfaces, build reusable components, consume APIs and test user interactions.",
        "Build a responsive React career dashboard with API data, filters and accessibility checks.",
    ),
    job(
        "Full Stack Developer",
        "Web development",
        "javascript|react|node.js|express|mongodb|rest api|git|testing",
        "Deliver end-to-end full stack web applications with responsive frontend, authenticated backend and database integration.",
        "Build a MERN placement tracker with authenticated users, CRUD operations and deployment.",
    ),
    job(
        "Backend Developer",
        "Software engineering",
        "python|sql|rest api|docker|git|testing|system design|linux",
        "Design reliable APIs, relational databases and backend services with automated testing, performance and deployment.",
        "Build a documented REST API with PostgreSQL, Docker and automated integration tests.",
    ),
    job(
        "Machine Learning Intern",
        "AI & data",
        "python|machine learning|pandas|numpy|scikit-learn|statistics|data analysis|git",
        "Clean datasets, train classification and regression models, evaluate on unseen data, engineer features and document ML experiments.",
        "Build and evaluate a classification pipeline with a train-test split, metrics and a reproducible notebook.",
    ),
    job(
        "Data Analyst",
        "AI & data",
        "sql|excel|python|data analysis|pandas|statistics|data visualization|power bi",
        "Clean and analyze datasets, query databases, create business dashboards and communicate findings using visualizations.",
        "Create a sales analysis dashboard from a public dataset with SQL queries, charts and insights.",
    ),
    job(
        "Java Software Developer",
        "Software engineering",
        "java|oop|data structures|algorithms|sql|spring boot|git|testing",
        "Create reliable Java applications using object-oriented design, collections, Spring Boot services and database integration.",
        "Build a Spring Boot library management REST service with a database and JUnit tests.",
    ),
    job(
        "DevOps Engineer",
        "Cloud & infrastructure",
        "linux|git|docker|ci/cd|aws|networking|monitoring|kubernetes",
        "Automate cloud deployments and CI/CD pipelines, package services, monitor production infrastructure and troubleshoot failures.",
        "Containerize a small web service, automate deployment and add health checks and monitoring.",
    ),
]
JOB_MAP = {j["title"]: j for j in JOBS}


def score_resume(text, skills):
    words = len(re.findall(r"\b\w+\b", text))
    checks = [
        (
            "Readable content",
            15,
            min(15, round(words / 120 * 15)),
            "Use a selectable-text, concise resume with enough detail for each entry.",
        ),
        (
            "Education",
            15,
            15
            if re.search(
                r"\b(education|qualification|university|college|b\.?\s?tech|bachelor|degree)\b",
                text,
                re.IGNORECASE,
            )
            else 0,
            "Include your degree, institution and graduation year.",
        ),
        (
            "Projects",
            15,
            15 if re.search(r"\b(project|projects|portfolio)\b", text, re.IGNORECASE) else 0,
            "Describe at least one real project, your contribution and its outcome.",
        ),
        (
            "Experience or activities",
            15,
            15
            if re.search(
                r"\b(experience|internship|employment|volunteer|hackathon|activities|work experience)\b",
                text,
                re.IGNORECASE,
            )
            else 0,
            "Include genuine internships, hackathons, volunteering or relevant practical work.",
        ),
        (
            "Technical skills",
            20,
            min(20, len(skills) * 3),
            "List relevant skills you can demonstrate. Add concrete examples, not keyword stuffing.",
        ),
        (
            "Measurable evidence",
            10,
            10
            if re.search(
                r"\b\d+(?:\.\d+)?\s*(?:%|percent|(?:automated |unit |integration )?tests|users|requests|seconds|ms|hours|records|rows)\b|\b\d+(?:\.\d+)?%",
                text,
                re.IGNORECASE,
            )
            else 0,
            "Quantify genuine outcomes where possible (e.g., tests written or latency measured).",
        ),
        (
            "Contact or portfolio",
            10,
            10
            if re.search(
                r"\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b|github\.com/|linkedin\.com/|portfolio\s*:",
                text,
                re.IGNORECASE,
            )
            else 0,
            "Provide a professional email or verified portfolio link in the resume you submit to employers.",
        ),
    ]
    breakdown = [{"label": l, "maximum": m, "points": p, "tip": t} for l, m, p, t in checks]
    return sum(item["points"] for item in breakdown), breakdown


def similarities(resume, descriptions):
    try:
        vectors = TfidfVectorizer(
            stop_words="english", ngram_range=(1, 2), max_features=15000
        ).fit_transform([resume] + descriptions)
        return [
            round(float(x) * 100) for x in cosine_similarity(vectors[0:1], vectors[1:]).flatten()
        ]
    except ValueError:
        return [0] * len(descriptions)


def match_record(title, required, skills, similarity, category, project=""):
    matched = [skill for skill in required if skill in skills]
    missing = [skill for skill in required if skill not in skills]
    coverage = round(len(matched) / len(required) * 100) if required else None
    combined = round(0.7 * coverage + 0.3 * similarity) if coverage is not None else similarity
    return {
        "title": title,
        "required": required,
        "matched": matched,
        "missing": missing,
        "coverage": coverage,
        "similarity": similarity,
        "match": combined,
        "category": category,
        "project": project,
    }


def recommend_jobs(resume, skills):
    descriptions = [j["description"] + " " + " ".join(j["required"]) for j in JOBS]
    scores = similarities(resume + " " + " ".join(skills), descriptions)
    results = [
        match_record(j["title"], j["required"], skills, sim, j["category"], j["project"])
        for j, sim in zip(JOBS, scores)
    ]
    return sorted(results, key=lambda x: (-x["match"], -x["similarity"], x["title"]))


def custom_match(resume, skills, description):
    requirements = extract_skills(description)
    sim = similarities(resume + " " + " ".join(skills), [description])[0]
    return match_record("Custom job description", requirements, skills, sim, "Custom comparison")


def analyze_resume(text, target="", description=""):
    skills = extract_skills(text)
    score, breakdown = score_resume(text, skills)
    recommendations = recommend_jobs(text, skills)
    best = recommendations[0] if recommendations[0]["match"] > 0 else None
    selected = next((item for item in recommendations if item["title"] == target), best)
    return {
        "score": score,
        "breakdown": breakdown,
        "skills": skills,
        "recommendations": recommendations,
        "selected": selected,
        "custom": custom_match(text, skills, description) if description else None,
    }


LEARNING = {
    "python": ("Functions, collections and OOP", "Build a CLI utility with file I/O and tests."),
    "java": (
        "Classes, collections and exceptions",
        "Write a console app using collections and OOP.",
    ),
    "javascript": ("ES6, DOM and async/await", "Build an interactive page that fetches API data."),
    "typescript": (
        "Types, interfaces and generics",
        "Convert a small JavaScript app to TypeScript.",
    ),
    "html": ("Semantic elements and accessible forms", "Create an accessible resume page."),
    "css": ("Flexbox, Grid and responsive layouts", "Make a mobile-first dashboard layout."),
    "react": (
        "Components, props, state and hooks",
        "Build a searchable list with reusable components.",
    ),
    "node.js": ("Event loop, modules and async I/O", "Create a JSON API with Node.js."),
    "express": (
        "Routing, middleware and error handling",
        "Add validated CRUD routes with Express.",
    ),
    "mongodb": (
        "Documents, aggregation and indexes",
        "Store and query a collection of job listings.",
    ),
    "flask": ("Routes, templates and request handling", "Build a small Flask API with validation."),
    "sql": ("SELECT, JOIN, GROUP BY and indexes", "Answer ten questions using a sample database."),
    "rest api": ("HTTP methods, status codes and JSON", "Document and test a CRUD API."),
    "git": (
        "Commits, branches and pull requests",
        "Use branches and meaningful commits in a project.",
    ),
    "testing": (
        "Unit tests, integration tests and edge cases",
        "Add automated tests for five core workflows.",
    ),
    "data structures": (
        "Arrays, stacks, queues, trees and maps",
        "Solve ten problems and explain complexity.",
    ),
    "algorithms": (
        "Searching, sorting and time complexity",
        "Implement and compare three algorithms.",
    ),
    "oop": (
        "Encapsulation, inheritance and polymorphism",
        "Refactor a program into cohesive classes.",
    ),
    "spring boot": (
        "Controllers, services and repositories",
        "Create a Spring Boot REST endpoint.",
    ),
    "machine learning": (
        "Classification, regression and validation",
        "Compare two models on a labeled dataset.",
    ),
    "pandas": ("DataFrames, cleaning and grouping", "Clean a CSV and produce a summary report."),
    "numpy": (
        "Arrays, indexing and vectorized operations",
        "Implement basic numerical operations on arrays.",
    ),
    "scikit-learn": (
        "Preprocessing, pipelines and metrics",
        "Train a model with a held-out test split.",
    ),
    "statistics": (
        "Distributions, mean, variance and sampling",
        "Explain a dataset using descriptive statistics.",
    ),
    "data analysis": (
        "Exploration, missing values and interpretation",
        "Present three evidence-based dataset findings.",
    ),
    "data visualization": (
        "Chart choice, axes and interpretation",
        "Create clear charts from a real dataset.",
    ),
    "power bi": ("Data model, visuals and DAX basics", "Build a dashboard with filters and KPIs."),
    "excel": ("Formulas, pivot tables and charts", "Summarize a dataset with a pivot table."),
    "linux": (
        "Shell, permissions, processes and logs",
        "Set up and troubleshoot a local Linux service.",
    ),
    "docker": (
        "Images, containers, volumes and networks",
        "Write a Dockerfile and run the app locally.",
    ),
    "ci/cd": (
        "Build, test and deployment pipelines",
        "Add automated tests to a GitHub Actions workflow.",
    ),
    "aws": (
        "IAM basics, compute and storage",
        "Design a small cloud deployment; use a local lab or budget alerts.",
    ),
    "networking": (
        "DNS, TCP/IP, HTTP and ports",
        "Trace a request and explain a failed connection.",
    ),
    "monitoring": (
        "Metrics, logs, alerts and health checks",
        "Add a health endpoint and a monitoring dashboard.",
    ),
    "kubernetes": (
        "Pods, deployments and services",
        "Deploy a sample app on a local Kubernetes cluster.",
    ),
    "system design": (
        "API design, scaling, caching and reliability",
        "Draw and explain a service architecture.",
    ),
}


def build_roadmap(role, skills, custom=None):
    if custom is not None:
        focus = ", ".join((custom["missing"] or custom["required"])[:3])
        job_info = {
            "required": custom["required"],
            "project": f"Build a small project using {focus}. Document the problem, show a working example and include test results that relate to the posting.",
        }
    else:
        job_info = JOB_MAP[role]
    missing = [skill for skill in job_info["required"] if skill not in skills]
    weeks = [
        {"title": title, "tasks": []}
        for title in (
            "Build foundations",
            "Develop core skills",
            "Apply your knowledge",
            "Ship a portfolio project",
        )
    ]
    for index, skill in enumerate(missing):
        number = min(2, index * 3 // max(1, len(missing)))
        topic, practical = LEARNING.get(
            skill,
            (
                "Core concepts and documentation",
                "Complete a small implementation and document your learning.",
            ),
        )
        weeks[number]["tasks"].append(
            {"key": skill, "title": skill, "topic": topic, "practical": practical}
        )
    weeks[3]["tasks"].append(
        {
            "key": "portfolio-project",
            "title": "Portfolio project",
            "topic": "Connect your skills in a real project",
            "practical": job_info["project"],
        }
    )
    return weeks


# Curated prompts, concept rubrics and sample answers; not generated by an LLM.
def question(prompt, concepts, answer):
    return {"q": prompt, "keywords": concepts.split("|"), "model_answer": answer}


INTERVIEWS = {
    "Python Developer": [
        question(
            "What is the difference between a list and a tuple in Python?",
            "mutable|immutable|list|tuple",
            "Lists are mutable sequences; tuples are immutable sequences. Lists suit changing collections, while tuples suit fixed records. A tuple containing unhashable items is itself unhashable.",
        ),
        question(
            "How does exception handling work in Python?",
            "try|except|finally|exception",
            "Place risky code in try, catch specific exceptions in except, and use finally for cleanup that must run regardless of success or failure.",
        ),
        question(
            "How would you design a REST API endpoint?",
            "http|request|response|status code",
            "Choose a resource URL and HTTP method, validate the request, perform the operation, and return a structured response with an appropriate status code.",
        ),
        question(
            "Why use a database index?",
            "index|query|search|performance",
            "An index supports faster lookups for suitable queries but consumes storage and adds write overhead. Inspect query plans to verify the benefit.",
        ),
        question(
            "What is encapsulation in object-oriented programming?",
            "class|data|methods|interface",
            "Encapsulation combines state and methods in a class while exposing a clear interface. It restricts inappropriate access to internal implementation details.",
        ),
    ],
    "Frontend Developer": [
        question(
            "Explain the responsibilities of HTML, CSS and JavaScript.",
            "structure|style|behavior|interaction",
            "HTML provides semantic structure, CSS controls presentation and layout, and JavaScript implements dynamic behavior and user interactions.",
        ),
        question(
            "How do you make a website responsive?",
            "viewport|layout|media queries|flexbox",
            "Use flexible layouts such as Grid or Flexbox, set the viewport, choose content-based breakpoints with media queries and test on different screen sizes.",
        ),
        question(
            "How does the DOM relate to web pages?",
            "document|tree|nodes|elements",
            "The DOM represents the document as a tree of nodes. JavaScript can query elements, update content and respond to events.",
        ),
        question(
            "Why use React components and state?",
            "reusable|state|props|render",
            "Components encapsulate reusable UI. Props pass inputs from a parent, and state stores data that may trigger a render when updated.",
        ),
        question(
            "How would you handle an unsuccessful API request?",
            "error|status|loading|retry",
            "Represent loading, success and error states. Inspect response status, show actionable feedback, and offer a retry when appropriate.",
        ),
    ],
    "Full Stack Developer": [
        question(
            "Describe the request flow in a MERN application.",
            "react|express|node|mongodb",
            "React sends a request to an Express route running on Node.js. The server validates and queries MongoDB, then responds with JSON that updates the UI.",
        ),
        question(
            "What is middleware?",
            "request|response|next|validation",
            "Middleware processes a request before or after route handlers. In Express it can validate input, authenticate users, log requests or handle errors by calling next.",
        ),
        question(
            "How should user passwords be stored?",
            "hash|salt|password|bcrypt",
            "Store salted password hashes using an appropriate password-hashing algorithm such as bcrypt or Argon2, never plaintext or reversible encryption.",
        ),
        question(
            "How would you model related data in MongoDB?",
            "document|reference|embed|query",
            "Embed data that is frequently read together and stays reasonably bounded; reference separate documents when relationships grow or require independent updates.",
        ),
        question(
            "How do you deploy and test a full-stack project?",
            "environment|build|test|deployment",
            "Use environment variables for configuration, run repeatable builds and automated tests, deploy the service, then verify health and monitor errors.",
        ),
    ],
    "Backend Developer": [
        question(
            "Explain HTTP idempotency.",
            "request|same|effect|retry",
            "An idempotent request has the same intended effect when repeated as when made once. GET, PUT and DELETE are defined as idempotent; POST generally is not.",
        ),
        question(
            "How would you improve a slow database query?",
            "index|query|execution plan|measure",
            "Measure query latency and inspect its execution plan, add suitable indexes or rewrite inefficient joins, then benchmark before and after.",
        ),
        question(
            "What is caching and when is it useful?",
            "cache|latency|invalidation|data",
            "Caching stores frequently accessed data to reduce latency and load. Select a TTL or invalidation policy that balances speed and freshness.",
        ),
        question(
            "How do you validate and protect API input?",
            "validate|parameterized|authentication|authorization",
            "Validate types and bounds, use parameterized SQL, authenticate users and check authorization on each protected resource.",
        ),
        question(
            "What should a reliable health check do?",
            "dependency|status|database|timeout",
            "Return a quick status indicating readiness, verify essential dependencies such as the database and keep timeouts bounded.",
        ),
    ],
    "Machine Learning Intern": [
        question(
            "What is supervised learning?",
            "labeled|training|input|output",
            "Supervised learning fits a model on labeled input-output examples and evaluates its ability to predict outcomes on unseen data.",
        ),
        question(
            "Explain overfitting and how to reduce it.",
            "training|generalization|regularization|validation",
            "Overfitting occurs when a model captures training noise and generalizes poorly. Use validation, regularization, simpler models or more representative training data.",
        ),
        question(
            "How do classification and regression differ?",
            "class|category|continuous|numeric",
            "Classification predicts categories or class probabilities; regression predicts continuous numeric values.",
        ),
        question(
            "Why use a train-test split?",
            "training|test|unseen|evaluation",
            "Fit transformations and models only using training data, then use held-out unseen test data for an unbiased final evaluation.",
        ),
        question(
            "What does a confusion matrix show?",
            "true positive|false positive|true negative|false negative",
            "For binary classification, the matrix counts true positives, false positives, true negatives and false negatives. These support metrics such as precision and recall.",
        ),
    ],
    "Data Analyst": [
        question(
            "What is the difference between data and information?",
            "raw|processed|meaning|context",
            "Raw data consists of observations. Processing and interpreting data in context creates information that can inform decisions.",
        ),
        question(
            "Explain a SQL JOIN.",
            "tables|rows|condition|keys",
            "A JOIN combines rows from tables using a condition, often matching keys. INNER JOIN keeps matches, while LEFT JOIN keeps all left-side rows.",
        ),
        question(
            "How do you clean a messy dataset?",
            "missing|duplicates|types|validation",
            "Profile the data, investigate missing values and duplicates, standardize types and formats, validate assumptions, and document all changes.",
        ),
        question(
            "How do you select a chart?",
            "comparison|trend|distribution|relationship",
            "Use bars for comparisons, lines for trends, histograms for distributions and scatterplots for relationships. Label axes and avoid misleading scales.",
        ),
        question(
            "How do mean and median respond to outliers?",
            "average|middle|outliers|median",
            "The mean is the arithmetic average and can be sensitive to outliers. The median is the middle ordered value and is often more robust.",
        ),
    ],
    "Java Software Developer": [
        question(
            "Explain inheritance in Java.",
            "class|extends|parent|reuse",
            "A subclass can extend a superclass to inherit accessible behavior and override methods. Prefer composition when inheritance does not model an is-a relationship.",
        ),
        question(
            "What is method overloading?",
            "method|parameters|same|compile",
            "Overloading declares methods with the same name but different parameter lists. Java selects the overload at compile time based on the argument types.",
        ),
        question(
            "How do interfaces and abstract classes differ?",
            "interface|abstract|implementation|contract",
            "An interface defines a contract and can include default methods. An abstract class can hold shared state and implementation, but Java allows only one direct superclass.",
        ),
        question(
            "What is a hash map?",
            "key|value|hash|collision",
            "A hash map associates keys with values using a hash function. Collisions are handled internally, and lookup is typically constant time on average.",
        ),
        question(
            "Why is exception handling important?",
            "exception|try|catch|error",
            "Exceptions communicate abnormal conditions. Catch specific exceptions where recovery is possible, propagate failures with useful context and ensure resources are closed.",
        ),
    ],
    "DevOps Engineer": [
        question(
            "What is the difference between a Docker image and container?",
            "image|container|layers|runtime",
            "An image is a packaged, layered template containing code and dependencies. A container is a runtime instance of an image with its own process and writable layer.",
        ),
        question(
            "Explain a CI/CD pipeline.",
            "build|test|integration|deployment",
            "Continuous integration builds and tests changes automatically. Continuous delivery or deployment prepares validated artifacts for release, optionally releasing automatically.",
        ),
        question(
            "How do you investigate high CPU usage on a server?",
            "metrics|process|logs|load",
            "Confirm the metric and timeframe, identify high-CPU processes, inspect logs and traffic patterns, then test a targeted optimization or scaling action.",
        ),
        question(
            "What is the difference between monitoring and observability?",
            "metrics|logs|traces|health",
            "Monitoring tracks known health indicators and alerts. Observability uses metrics, logs and traces to infer system behavior and investigate unexpected issues.",
        ),
        question(
            "What is the role of a Kubernetes Deployment and Service?",
            "pods|replicas|deployment|service",
            "A Deployment manages desired pod replicas and rollouts. A Service gives a stable network endpoint that selects and routes to matching pods.",
        ),
    ],
}

# Accept common grammatical variants without matching fragments inside words.
CONCEPT_VARIANTS = {
    "labeled": ["labelled"],
    "generalization": ["generalisation", "generalize", "generalise"],
    "behavior": ["behaviour"],
    "regularization": ["regularisation"],
    "validation": ["validate"],
    "parameterized": ["parameterised"],
    "authorization": ["authorisation"],
    "style": ["styling"],
    "category": ["categories"],
    "class": ["classes"],
    "middle": ["midpoint"],
    "mean": ["average"],
    "ci/cd": ["ci cd"],
    "continuous": ["continuous values"],
    "data": ["dataset", "datasets"],
    "runtime": ["running"],
    "index": ["indexes", "indices"],
}


def concept_present(answer, concept):
    terms = [concept] + CONCEPT_VARIANTS.get(concept, [])
    if concept.endswith("s") and not concept.endswith("ss"):
        terms.append(concept[:-1])
    else:
        terms.append(concept + "s")
    return any(contains(answer, term) for term in terms)


def evaluate_interview(role, answers):
    results = []
    for q, answer in zip(INTERVIEWS[role], answers):
        hit = [concept for concept in q["keywords"] if concept_present(answer, concept)]
        missing = [concept for concept in q["keywords"] if concept not in hit]
        points = round(len(hit) / len(q["keywords"]) * 100)
        suggestion = (
            (
                "Explain the missing concepts in your own words: "
                + ", ".join(missing)
                + ". Then add an example."
            )
            if missing
            else "All rubric terms were detected. Compare your explanation with the sample answer and practice a concrete example."
        )
        results.append(
            {
                "question": q["q"],
                "score": points,
                "hits": hit,
                "missing": missing,
                "feedback": suggestion,
                "model_answer": q["model_answer"],
                "answered": bool(answer.strip()),
            }
        )
    return {
        "score": round(sum(r["score"] for r in results) / len(results)),
        "results": results,
        "answered": sum(r["answered"] for r in results),
    }
