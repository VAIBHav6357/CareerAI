import hmac
import io
import json
import os
import re
import secrets
import sqlite3
import textwrap
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import fitz  # PyMuPDF
from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from itsdangerous import BadData, URLSafeTimedSerializer
from werkzeug.utils import secure_filename

import voice
from career import (
    INTERVIEWS,
    JOB_MAP,
    analyze_resume,
    build_roadmap,
    evaluate_interview,
)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DATA_DIR", str(BASE_DIR / "instance"))).expanduser().resolve()
DB_PATH = DATA_DIR / "career_assistant.db"
MAX_PDF_SIZE = 5 * 1024 * 1024
MAX_PDF_PAGES = 50
MAX_TEXT_CHARS = 100_000
CUSTOM_ROLE = "Custom job description"

app = Flask(__name__)
production = os.environ.get("APP_ENV", "development").lower() == "production"
secret_key = os.environ.get("SECRET_KEY")
if production and (
    not secret_key or len(secret_key) < 32 or secret_key == "change-this-development-key"
):
    raise RuntimeError("Set SECRET_KEY to a random value of at least 32 characters in production.")


def local_secret():
    """Reuse a local-only secret across development restarts."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = DATA_DIR / ".secret-key"
    try:
        with path.open("x", encoding="utf-8") as file:
            path.chmod(0o600)
            file.write(secrets.token_hex(32))
    except FileExistsError:
        pass
    return path.read_text(encoding="utf-8").strip()


app.secret_key = secret_key or local_secret()
voice_signer = URLSafeTimedSerializer(app.secret_key, salt="careerai-interview-v3")
app.config.update(
    MAX_CONTENT_LENGTH=MAX_PDF_SIZE + 64 * 1024,  # Allow multipart form overhead.
    MAX_FORM_MEMORY_SIZE=128 * 1024,
    MAX_FORM_PARTS=20,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "1" if production else "0") == "1",
)


@app.before_request
def protect_forms():
    if request.endpoint in {"static", "health"}:
        return
    if "visitor_id" not in session:
        session["visitor_id"] = secrets.token_hex(24)
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    if request.method == "POST":
        token = request.form.get("csrf_token", "")
        if not hmac.compare_digest(token.encode("utf-8"), session["csrf_token"].encode("utf-8")):
            abort(400, description="This form has expired. Reload the page and try again.")


@app.after_request
def security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'self'"
    )
    if request.endpoint != "static":
        response.headers["Cache-Control"] = "no-store"
    return response


def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with closing(get_db()) as conn, conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner_id TEXT NOT NULL,
                filename TEXT NOT NULL,
                extracted_text TEXT NOT NULL DEFAULT '',
                skills TEXT NOT NULL,
                resume_score INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                result_json TEXT DEFAULT NULL
            )
        """)
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(analyses)")}
        if "owner_id" not in cols:
            conn.execute("ALTER TABLE analyses ADD COLUMN owner_id TEXT NOT NULL DEFAULT ''")
        if "result_json" not in cols:
            conn.execute("ALTER TABLE analyses ADD COLUMN result_json TEXT DEFAULT NULL")
        if "is_demo" not in cols:
            conn.execute("ALTER TABLE analyses ADD COLUMN is_demo INTEGER NOT NULL DEFAULT 0")
            conn.execute(
                "UPDATE analyses SET is_demo=1 WHERE filename='Sample developer resume (demo)'"
            )
        conn.execute("CREATE INDEX IF NOT EXISTS analyses_owner_idx ON analyses(owner_id, id)")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS interviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner_id TEXT NOT NULL,
                role TEXT NOT NULL,
                score INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                result_json TEXT NOT NULL
            )
        """)
        if "run_id" not in {c["name"] for c in conn.execute("PRAGMA table_info(interviews)")}:
            conn.execute("ALTER TABLE interviews ADD COLUMN run_id TEXT")
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS interview_runs ON interviews(owner_id,run_id)"
        )
        conn.execute(
            "CREATE TABLE IF NOT EXISTS coach_usage(day INTEGER,visitor TEXT,calls INTEGER,PRIMARY KEY(day,visitor))"
        )
        conn.execute("CREATE INDEX IF NOT EXISTS interviews_owner_idx ON interviews(owner_id, id)")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS roadmap_progress (
                owner_id TEXT NOT NULL,
                role TEXT NOT NULL,
                task TEXT NOT NULL,
                PRIMARY KEY (owner_id, role, task)
            )
        """)


def now():
    return datetime.now(UTC).isoformat(timespec="seconds")


def owner():
    return session["visitor_id"]


def load_analysis(analysis_id):
    if not 0 < analysis_id < 2**63:
        abort(404)
    with closing(get_db()) as conn:
        row = conn.execute(
            "SELECT * FROM analyses WHERE id=? AND owner_id=?", (analysis_id, owner())
        ).fetchone()
    if row is None:
        abort(404)
    return row


def last_analysis():
    with closing(get_db()) as conn:
        return conn.execute(
            "SELECT * FROM analyses WHERE owner_id=? AND is_demo=0 ORDER BY id DESC LIMIT 1",
            (owner(),),
        ).fetchone()


def latest_skills(row):
    return [item.strip() for item in row["skills"].split(",") if item.strip()] if row else []


def extract_pdf_text(data):
    if not data.startswith(b"%PDF-"):
        raise ValueError("Not a PDF")
    chunks = []
    length = 0
    with fitz.open(stream=data, filetype="pdf") as pdf:
        if pdf.needs_pass or pdf.page_count > MAX_PDF_PAGES:
            raise ValueError("Unsupported PDF")
        for page in pdf:
            chunk = page.get_text()
            length += len(chunk)
            if length > MAX_TEXT_CHARS:
                raise ValueError("Too much text")
            chunks.append(chunk)
    return "\n".join(chunks).strip()


def roles():
    return list(JOB_MAP)


@app.context_processor
def context():
    return {"role_list": roles(), "csrf": session.get("csrf_token", "")}


@app.get("/")
def index():
    with closing(get_db()) as conn:
        recent = conn.execute(
            "SELECT id,filename,resume_score,skills,created_at,result_json FROM analyses WHERE owner_id=? AND is_demo=0 ORDER BY id DESC LIMIT 6",
            (owner(),),
        ).fetchall()
        attempts = conn.execute(
            "SELECT id, role, score, created_at FROM interviews WHERE owner_id=? ORDER BY id DESC LIMIT 5",
            (owner(),),
        ).fetchall()
        total = conn.execute(
            "SELECT COUNT(*) FROM analyses WHERE owner_id=? AND is_demo=0", (owner(),)
        ).fetchone()[0]
        attempt_count = conn.execute(
            "SELECT COUNT(*) FROM interviews WHERE owner_id=?", (owner(),)
        ).fetchone()[0]
    latest = recent[0] if recent else None
    report = json.loads(latest["result_json"]) if latest and latest["result_json"] else None
    skills = latest_skills(latest)
    return render_template(
        "index.html",
        recent=recent,
        latest=latest,
        report=report,
        total=total,
        attempts=attempts,
        attempt_count=attempt_count,
        skills=skills,
    )


@app.route("/analyze", methods=["GET", "POST"])
def analyze():
    if request.method == "GET":
        return render_template("analyze.html", selected=request.args.get("role", ""))
    target = request.form.get("role", "")
    description = request.form.get("description", "").strip()
    source = request.form.get("source", "pdf")
    if target and target not in JOB_MAP:
        abort(400, description="Choose a listed role.")
    if len(description) > 10000:
        flash("Job descriptions must be 10,000 characters or fewer.", "error")
        return redirect(url_for("analyze"))
    if source == "demo":
        filename = "Sample developer resume (demo)"
        resume = (BASE_DIR / "data" / "sample_resume_content.txt").read_text(encoding="utf-8")
    elif source == "text":
        filename = "Pasted resume"
        resume = request.form.get("resume_text", "").strip()
        if len(resume) > 20000:
            flash("Pasted resumes must be 20,000 characters or fewer.", "error")
            return redirect(url_for("analyze"))
    elif source == "pdf":
        file = request.files.get("resume")
        if not file or not file.filename:
            flash("Please choose a PDF resume.", "error")
            return redirect(url_for("analyze"))
        if not file.filename.lower().endswith(".pdf"):
            flash("Only PDF files are supported.", "error")
            return redirect(url_for("analyze"))
        filename = secure_filename(file.filename)[:200] or "resume.pdf"
        data = file.read(MAX_PDF_SIZE + 1)
        if len(data) > MAX_PDF_SIZE:
            flash("File is too large. Maximum upload size is 5 MB.", "error")
            return redirect(url_for("analyze"))
        try:
            resume = extract_pdf_text(data)
        except (ValueError, RuntimeError, fitz.FileDataError, fitz.EmptyFileError):
            flash(
                "Please upload a valid, unencrypted PDF with at most 50 pages and 100,000 characters of text.",
                "error",
            )
            return redirect(url_for("analyze"))
        if not resume:
            flash(
                "No selectable text was found. Scanned PDFs need OCR; use a text PDF or paste your resume.",
                "error",
            )
            return redirect(url_for("analyze"))
    else:
        abort(400)
    if not resume.strip():
        flash("Add some resume text before running the analysis.", "error")
        return redirect(url_for("analyze"))
    result = analyze_resume(resume, target, description)
    with closing(get_db()) as conn, conn:
        cursor = conn.execute(
            "INSERT INTO analyses(owner_id,filename,extracted_text,skills,resume_score,created_at,result_json,is_demo) VALUES(?,?,?,?,?,?,?,?)",
            (
                owner(),
                filename,
                "",
                ", ".join(result["skills"]),
                result["score"],
                now(),
                json.dumps(result),
                int(source == "demo"),
            ),
        )
        analysis_id = cursor.lastrowid
    return redirect(url_for("analysis_detail", analysis_id=analysis_id))


@app.get("/analysis/<int:analysis_id>")
def analysis_detail(analysis_id):
    row = load_analysis(analysis_id)
    if not row["result_json"]:
        flash(
            "This older analysis has no detailed report. Analyze the resume again with the upgraded engine.",
            "info",
        )
        return redirect(url_for("history"))
    result = json.loads(row["result_json"])
    previous = None
    if not row["is_demo"]:
        with closing(get_db()) as conn:
            previous = conn.execute(
                "SELECT id FROM analyses WHERE owner_id=? AND id<? AND is_demo=0 AND result_json IS NOT NULL ORDER BY id DESC LIMIT 1",
                (owner(), analysis_id),
            ).fetchone()
    return render_template("results.html", row=row, result=result, previous=previous)


@app.get("/compare")
def compare():
    with closing(get_db()) as conn:
        versions = conn.execute(
            "SELECT id,filename,created_at,resume_score FROM analyses WHERE owner_id=? AND is_demo=0 AND result_json IS NOT NULL ORDER BY id DESC LIMIT 50",
            (owner(),),
        ).fetchall()
    if len(versions) < 2:
        flash("Compare two personal resume reports after analyzing a second resume.", "info")
        return redirect(url_for("history"))
    left = load_analysis(request.args.get("before", versions[1]["id"], type=int))
    right = load_analysis(request.args.get("after", versions[0]["id"], type=int))
    if left["id"] == right["id"] or any(
        row["is_demo"] or not row["result_json"] for row in (left, right)
    ):
        flash("Choose two different personal reports with detailed scores.", "info")
        return redirect(url_for("compare"))
    if left["id"] > right["id"]:
        left, right = right, left
    versions = list(versions)
    for row in (left, right):
        if not any(v["id"] == row["id"] for v in versions):
            versions.append(row)
    a, b = [json.loads(row["result_json"]) for row in (left, right)]
    old_skills, new_skills = set(a["skills"]), set(b["skills"])
    before = {item["label"]: item["points"] for item in a["breakdown"]}
    changes = [
        {
            "label": item["label"],
            "maximum": item["maximum"],
            "before": before[item["label"]],
            "after": item["points"],
            "delta": item["points"] - before[item["label"]],
        }
        for item in b["breakdown"]
        if item["label"] in before
    ]
    return render_template(
        "compare.html",
        versions=versions,
        left=left,
        right=right,
        changes=changes,
        added=sorted(new_skills - old_skills),
        removed=sorted(old_skills - new_skills),
        delta=b["score"] - a["score"],
    )


@app.get("/analysis/<int:analysis_id>/report.pdf")
def export_report(analysis_id):
    row = load_analysis(analysis_id)
    if not row["result_json"]:
        abort(404)
    result = json.loads(row["result_json"])
    # Report contains only derived findings, not the resume or job description text.
    with fitz.open() as doc:
        page = None
        y = 0

        def add(text, size=10.5, color=(0.12, 0.18, 0.26), bold=False):
            nonlocal page, y
            clean = str(text).encode("latin-1", "replace").decode("latin-1")
            for line in textwrap.wrap(
                clean, width=82 if size < 12 else 62, replace_whitespace=True
            ) or [""]:
                if page is None or y > 780:
                    page = doc.new_page(width=595, height=842)
                    page.draw_rect(fitz.Rect(0, 0, 595, 12), color=None, fill=(0.13, 0.42, 0.39))
                    page.insert_text(
                        (42, 30),
                        "CareerAI  |  Career readiness report",
                        fontsize=9,
                        color=(0.23, 0.4, 0.4),
                    )
                    y = 58
                page.insert_text(
                    (42, y), line, fontsize=size, fontname="hebo" if bold else "helv", color=color
                )
                y += size + 7

        add("Resume readiness report", 23, bold=True)
        add(row["filename"] + " | " + row["created_at"][:10])
        add("Resume completeness: " + str(result["score"]) + "/100", 16, bold=True)
        add("A heuristic indicator, not an official ATS score or hiring prediction.")
        add("Completeness breakdown", 14, bold=True)
        for item in result["breakdown"]:
            add(f"{item['label']}: {item['points']}/{item['maximum']}")
            if item["points"] < item["maximum"]:
                add(item["tip"])
        add("Detected skills", 14, bold=True)
        add(", ".join(result["skills"]) or "No supported skills detected")
        add("Role recommendations", 14, bold=True)
        add("Match = 70% skill coverage + 30% TF-IDF similarity.")
        for job in result["recommendations"]:
            add(
                f"{job['title']}: {job['match']}% match | skill coverage {job['coverage']}% | text similarity {job['similarity']}%"
            )
        chosen = result["selected"]
        if chosen:
            add("Target role: " + chosen["title"], 14, bold=True)
            add("Missing skills: " + (", ".join(chosen["missing"]) or "No listed gaps"))
            add("Portfolio project: " + chosen["project"])
        else:
            add("No role matched. Select a target manually or add relevant experience.")
        if result["custom"]:
            custom = result["custom"]
            add("Custom job comparison", 14, bold=True)
            add(f"Match: {custom['match']}% | Text similarity: {custom['similarity']}%")
            add("Detected keyword gaps: " + (", ".join(custom["missing"]) or "None detected"))
        pdf = io.BytesIO(doc.tobytes())
    return send_file(
        pdf,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"careerai-report-{analysis_id}.pdf",
    )


@app.route("/interview", methods=["GET", "POST"])
def interview():
    role = request.args.get("role", "")
    if request.method == "POST":
        role = request.form.get("role", "")
        if role not in INTERVIEWS:
            flash("Please select a valid role.", "error")
            return redirect(url_for("interview"))
        if request.form.get("action") == "evaluate":
            answers = [request.form.get(f"answer_{i}", "") for i in range(len(INTERVIEWS[role]))]
            if any(len(answer) > 4000 for answer in answers):
                abort(400, description="Each answer must be 4,000 characters or fewer.")
            if not any(answer.strip() for answer in answers):
                flash("Write at least one answer before submitting.", "error")
                return redirect(url_for("interview", role=role))
            evaluation = evaluate_interview(role, answers)
            with closing(get_db()) as conn, conn:
                cursor = conn.execute(
                    "INSERT INTO interviews(owner_id,role,score,created_at,result_json) VALUES(?,?,?,?,?)",
                    (owner(), role, evaluation["score"], now(), json.dumps(evaluation)),
                )
                attempt_id = cursor.lastrowid
            return redirect(url_for("interview_detail", attempt_id=attempt_id))
        return redirect(url_for("interview", role=role))
    questions = INTERVIEWS.get(role)
    return render_template("interview.html", selected=role, questions=questions)


@app.get("/interview/<int:attempt_id>")
def interview_detail(attempt_id):
    if not 0 < attempt_id < 2**63:
        abort(404)
    with closing(get_db()) as conn:
        row = conn.execute(
            "SELECT * FROM interviews WHERE id=? AND owner_id=?", (attempt_id, owner())
        ).fetchone()
    if row is None:
        abort(404)
    return render_template(
        "interview_result.html", row=row, evaluation=json.loads(row["result_json"])
    )


@app.get("/voice")
def voice_room():
    role = request.args.get("role", "")
    if role not in INTERVIEWS:
        role = "Python Developer"
    return render_template(
        "voice.html",
        selected=role,
        levels=voice.LEVELS,
        cloud=voice.cloud_enabled(),
        new_session=secrets.token_hex(16),
    )


def read_ticket(ticket, role, level, run, index):
    try:
        record = voice_signer.loads(ticket, max_age=4 * 3600)
    except BadData:
        abort(400, description="Invalid or expired practice round.")
    if record["binding"] != [owner(), role, level, run, index]:
        abort(400, description="Practice round mismatch.")
    return record["review"]


@app.post("/voice/turn")
def voice_turn():
    role = request.form.get("role", "")
    level = request.form.get("level", "")
    run = request.form.get("run", "")
    pos = request.form.get("index", type=int)
    if role not in INTERVIEWS or level not in voice.LEVELS or not re.fullmatch("[0-9a-f]{32}", run):
        abort(400)
    if pos is None or not 0 <= pos < len(INTERVIEWS[role]):
        abort(400)
    if request.form.get("action") == "prompt":
        return {"prompt": voice.prompt_for(INTERVIEWS[role][pos], level)}
    answer = request.form.get("answer", "").strip()
    if not 1 <= len(answer) <= 4000:
        abort(400)
    previous = None
    if request.form.get("previous"):
        previous = read_ticket(request.form["previous"], role, level, run, pos)
        if previous["expanded"]:
            abort(400)
    cloud = (
        request.form.get("cloud") == "yes"
        and voice.cloud_enabled()
        and voice.allow_cloud_call(get_db, owner())
    )
    review = voice.review_turn(role, level, pos, answer, previous, cloud)
    ticket = voice_signer.dumps({"binding": [owner(), role, level, run, pos], "review": review})
    return {
        "ticket": ticket,
        "feedback": review["feedback"],
        "engine": review["engine"],
        "followup": review["followup"] if not previous else None,
    }


@app.post("/voice/finish")
def voice_finish():
    role = request.form.get("role", "")
    level = request.form.get("level", "")
    run = request.form.get("run", "")
    if role not in INTERVIEWS or level not in voice.LEVELS or not re.fullmatch("[0-9a-f]{32}", run):
        abort(400)
    results = []
    for index in range(len(INTERVIEWS[role])):
        ticket = request.form.get(f"review_{index}")
        if ticket:
            item = read_ticket(ticket, role, level, run, index)
            item["position"] = index + 1
            results.append(item)
    if not results:
        abort(400)
    score = round(sum(item["score"] for item in results) / len(results))
    seconds = max(0, min(request.form.get("duration", 0, type=int), 14400))
    evaluation = {
        "mode": "voice",
        "level": level,
        "results": results,
        "score": score,
        "answered": len(results),
        "duration": seconds,
    }
    with closing(get_db()) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        duplicate = conn.execute(
            "SELECT id FROM interviews WHERE owner_id=? AND run_id=?", (owner(), run)
        ).fetchone()
        if duplicate:
            attempt = duplicate["id"]
        else:
            attempt = conn.execute(
                "INSERT INTO interviews(owner_id,role,score,created_at,result_json,run_id) VALUES(?,?,?,?,?,?)",
                (owner(), role, score, now(), json.dumps(evaluation), run),
            ).lastrowid
    return {"url": url_for("interview_detail", attempt_id=attempt)}


@app.get("/interview/<int:attempt_id>/report.pdf")
def interview_pdf(attempt_id):
    if not 0 < attempt_id < 2**63:
        abort(404)
    with closing(get_db()) as db:
        row = db.execute(
            "SELECT * FROM interviews WHERE id=? AND owner_id=?", (attempt_id, owner())
        ).fetchone()
    if not row:
        abort(404)
    evaluation = json.loads(row["result_json"])
    with fitz.open() as doc:
        page = None
        y = 900

        def write(value, size=11, bold=False):
            nonlocal page, y
            font = "hebo" if bold else "helv"
            line = ""
            for word in textwrap.wrap(
                str(value)
                .translate(
                    str.maketrans({"“": chr(34), "”": chr(34), "’": chr(39), "–": "-", "—": "-"})
                )
                .encode("latin1", "replace")
                .decode("latin1"),
                width=44,
                break_long_words=True,
            ):
                for token in word.split():
                    if (
                        fitz.get_text_length(
                            (line + " " + token).strip(), fontname=font, fontsize=size
                        )
                        > 505
                    ):
                        draw(line, size, font)
                        line = ""
                    line = (line + " " + token).strip()
            if line:
                draw(line, size, font)
            y += 6

        def draw(line, size, font):
            nonlocal page, y
            if y + size > 790:
                page = doc.new_page(width=595, height=842)
                page.draw_rect(fitz.Rect(0, 0, 595, 42), color=None, fill=(0.05, 0.13, 0.21))
                page.insert_text(
                    (42, 27),
                    f"CareerAI   /   Interview review                                     {row['created_at'][:10]}      -      {len(doc)}",
                    fontsize=11,
                    color=(0.87, 1, 0.94),
                )
                y = 77
            page.insert_text(
                (42, y),
                line,
                fontname=font,
                fontsize=size,
                color=(0.04, 0.32, 0.30) if font == "hebo" else (0.08, 0.14, 0.2),
            )
            y += size + 5

        write(row["role"], 20, True)
        write(
            f"Concept coverage {row['score']}%   |   {evaluation['answered']} of 5 answered   |   {evaluation.get('level', 'Written practice')}",
            12,
            True,
        )
        write(
            "Voice scores average submitted questions. Written scores cover all five. Keyword detection does not verify accuracy. Review AI feedback independently."
        )
        for index, item in enumerate(evaluation["results"], 1):
            if y > 640:
                y = 900
            write(f"{item.get('position', index)}. {item['question']} ({item['score']}%)", 13, True)
            write("Detected - " + (", ".join(item["hits"]) or "None"))
            write("To review - " + (", ".join(item["missing"]) or "None"))
            if item.get("expanded"):
                write(item["initial_engine"] + " - " + item["initial_feedback"])
                write("Follow-up - " + item["followup"], 11, True)
            write(item.get("engine", "Guided") + " - " + item["feedback"])
            write("Sample response", 11, True)
            write(item["model_answer"])
        data = io.BytesIO(doc.tobytes(deflate=True))
    return send_file(
        data,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"CareerAI-interview-{attempt_id}.pdf",
    )


def plan_context(fields):
    """Resolve the exact report opened by this browser for both viewing and updates."""
    raw_id = fields.get("report")
    if raw_id is None:
        row = last_analysis()
    elif raw_id == "0":
        row = None
    elif raw_id.isascii() and raw_id.isdigit() and len(raw_id) < 19:
        row = load_analysis(int(raw_id))
    else:
        abort(400)
    report_id = row["id"] if row else 0
    result = json.loads(row["result_json"]) if row and row["result_json"] else {}
    target = result.get("selected") or {}
    role = fields.get("role") or target.get("title") or roles()[0]
    custom = result.get("custom")
    available = bool(custom and custom["required"])
    if role not in JOB_MAP and not (role == CUSTOM_ROLE and available):
        abort(400, description="Choose a role available for this report.")
    scope = role
    if role == CUSTOM_ROLE or (row and row["is_demo"]):
        scope = f"report/{report_id}/{role}"
    weeks = build_roadmap(role, latest_skills(row), custom if role == CUSTOM_ROLE else None)
    return row, report_id, role, scope, weeks, available


@app.get("/roadmap")
def roadmap():
    row, report_id, role, scope, weeks, available = plan_context(request.args)
    with closing(get_db()) as conn:
        done = {
            item["task"]
            for item in conn.execute(
                "SELECT task FROM roadmap_progress WHERE owner_id=? AND role=?", (owner(), scope)
            )
        }
    tasks = [task["key"] for week in weeks for task in week["tasks"]]
    completed = sum(key in done for key in tasks)
    options = roles() + ([CUSTOM_ROLE] if available else [])
    return render_template(
        "roadmap.html",
        selected=role,
        latest=row,
        report_id=report_id,
        plan_roles=options,
        weeks=weeks,
        done=done,
        completed=completed,
        total=len(tasks),
        progress=round(completed / len(tasks) * 100),
    )


@app.post("/roadmap/progress")
def roadmap_progress():
    _, report_id, role, scope, weeks, _ = plan_context(request.form)
    task = request.form.get("task", "")
    valid = {item["key"] for week in weeks for item in week["tasks"]}
    if task not in valid or request.form.get("completed") not in ("0", "1"):
        abort(400)
    with closing(get_db()) as conn, conn:
        if request.form["completed"] == "1":
            conn.execute(
                "INSERT OR IGNORE INTO roadmap_progress VALUES(?,?,?)", (owner(), scope, task)
            )
        else:
            conn.execute(
                "DELETE FROM roadmap_progress WHERE owner_id=? AND role=? AND task=?",
                (owner(), scope, task),
            )
    return redirect(url_for("roadmap", role=role, report=report_id) + "#week-plan")


@app.get("/history")
def history():
    with closing(get_db()) as conn:
        rows = conn.execute(
            "SELECT id,filename,resume_score,skills,created_at,result_json,is_demo FROM analyses WHERE owner_id=? ORDER BY id DESC LIMIT 50",
            (owner(),),
        ).fetchall()
        attempts = conn.execute(
            "SELECT id,role,score,created_at,run_id FROM interviews WHERE owner_id=? ORDER BY id DESC LIMIT 50",
            (owner(),),
        ).fetchall()
        comparable = conn.execute(
            "SELECT COUNT(*) FROM analyses WHERE owner_id=? AND is_demo=0 AND result_json IS NOT NULL",
            (owner(),),
        ).fetchone()[0]
        has_tasks = conn.execute(
            "SELECT 1 FROM roadmap_progress WHERE owner_id=? LIMIT 1", (owner(),)
        ).fetchone()
    return render_template(
        "history.html", rows=rows, attempts=attempts, comparable=comparable, has_tasks=has_tasks
    )


@app.post("/history/<kind>/<int:item_id>/delete")
def delete_item(kind, item_id):
    if not 0 < item_id < 2**63:
        abort(404)
    table = {"resume": "analyses", "interview": "interviews"}.get(kind)
    if table is None:
        abort(404)
    with closing(get_db()) as conn, conn:
        deleted = conn.execute(f"DELETE FROM {table} WHERE id=? AND owner_id=?", (item_id, owner()))
        if not deleted.rowcount:
            abort(404)
        if kind == "resume":
            conn.execute(
                "DELETE FROM roadmap_progress WHERE owner_id=? AND role LIKE ?",
                (owner(), f"report/{item_id}/%"),
            )
    flash("Report deleted.", "success")
    return redirect(url_for("history"))


@app.post("/history/clear")
def clear_history():
    with closing(get_db()) as conn, conn:
        for table in ("analyses", "interviews", "roadmap_progress"):
            conn.execute(f"DELETE FROM {table} WHERE owner_id=?", (owner(),))
    flash("Your workspace history and roadmap progress were cleared.", "success")
    return redirect(url_for("history"))


@app.get("/health")
def health():
    try:
        with closing(get_db()) as conn:
            conn.execute("SELECT 1 FROM analyses LIMIT 1").fetchone()
            conn.execute("SELECT 1 FROM interviews LIMIT 1").fetchone()
    except sqlite3.Error:
        return {"status": "unavailable"}, 503
    return {"status": "ok"}, 200


@app.errorhandler(413)
def too_large(_error):
    flash("The submission is too large. PDF upload limit is 5 MB.", "error")
    return redirect(url_for("analyze"))


@app.errorhandler(400)
@app.errorhandler(404)
def client_error(error):
    return render_template("error.html", code=error.code, message=error.description), error.code


init_db()
if __name__ == "__main__":
    app.run(
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "5000")),
        debug=False,
    )
