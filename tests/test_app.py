"""Standard library unit + Flask integration tests; no extra dependencies."""

import io
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

import fitz

temporary_data = tempfile.TemporaryDirectory()
os.environ["DATA_DIR"] = temporary_data.name
os.environ["APP_ENV"] = "development"
os.environ["COOKIE_SECURE"] = "0"
os.environ["SECRET_KEY"] = "testing-key-not-a-real-production-secret"
from app import DB_PATH, app
from career import (
    JOB_MAP,
    analyze_resume,
    build_roadmap,
    evaluate_interview,
    extract_skills,
    score_resume,
)


def pdf(text):
    with fitz.open() as document:
        page = document.new_page()
        if text:
            page.insert_text((50, 50), text)
        return io.BytesIO(document.tobytes())


class CareerAssistantTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()
        self.token = self.get_token(self.client)

    def get_token(self, client):
        self.assertEqual(client.get("/").status_code, 200)
        with client.session_transaction() as session:
            return session["csrf_token"]

    def upload(self, file, filename="private-resume.pdf"):
        return self.client.post(
            "/analyze",
            data={"csrf_token": self.token, "source": "pdf", "resume": (file, filename)},
            content_type="multipart/form-data",
            follow_redirects=True,
        )

    def analyze_text(
        self, text="Education: University. Projects: Python, Flask, SQL, Git.", **options
    ):
        return self.client.post(
            "/analyze",
            data={"csrf_token": self.token, "source": "text", "resume_text": text, **options},
            follow_redirects=True,
        )

    def practice(self):
        return self.client.post(
            "/interview",
            data={
                "csrf_token": self.token,
                "action": "evaluate",
                "role": "Python Developer",
                "answer_0": "A list is mutable; a tuple is immutable.",
            },
            follow_redirects=True,
        )

    def test_public_pages_and_health(self):
        for path in (
            "/",
            "/analyze",
            "/interview",
            "/roadmap",
            "/history",
            "/interview?role=DevOps+Engineer",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)
        self.assertEqual(self.client.get("/health").json, {"status": "ok"})
        for path in ("/static/css/style.css", "/static/js/app.js"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            response.close()

    def test_pdf_analysis_and_persistent_report(self):
        self.assertTrue(Path(DB_PATH).exists())
        response = self.upload(pdf("Education: University. Projects: Python, Flask, SQL, Git."))
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Your career insights", response.data)
        self.assertIn(b"Python Developer", response.data)
        self.assertIn(b"python", response.data)
        self.assertIn(b"private-resume.pdf", self.client.get("/history").data)
        self.assertEqual(self.client.get(response.request.path).status_code, 200)

    def test_report_pdf_export(self):
        response = self.analyze_text()
        report = self.client.get(response.request.path + "/report.pdf")
        self.assertEqual(report.status_code, 200)
        self.assertEqual(report.content_type, "application/pdf")
        with fitz.open(stream=report.data, filetype="pdf") as document:
            text = " ".join(page.get_text() for page in document)
        self.assertIn("Resume readiness report", text)
        self.assertIn("Role recommendations", text)

    def test_custom_description(self):
        response = self.analyze_text(
            "Python, SQL, Docker",
            role="DevOps Engineer",
            description="Python, Docker, Kubernetes, AWS",
        )
        self.assertIn(b"Custom job description comparison", response.data)
        self.assertIn(b"kubernetes", response.data)
        self.assertIn(b"Next up: DevOps Engineer", response.data)

    def test_demo(self):
        response = self.client.post(
            "/analyze", data={"csrf_token": self.token, "source": "demo"}, follow_redirects=True
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Sample developer resume", response.data)
        self.assertIn(b"node.js", response.data)

    def test_invalid_and_blank_pdfs(self):
        self.assertIn(b"valid, unencrypted PDF", self.upload(io.BytesIO(b"not a PDF")).data)
        self.assertIn(b"No selectable text", self.upload(pdf("")).data)
        self.assertIn(b"Only PDF", self.upload(io.BytesIO(b"hello"), "resume.txt").data)

    def test_oversized_pdf(self):
        self.assertIn(b"too large", self.upload(io.BytesIO(b"x" * (5 * 1024 * 1024 + 1))).data)
        self.assertIn(b"too large", self.upload(io.BytesIO(b"x" * (6 * 1024 * 1024))).data)

    def test_text_and_description_limits(self):
        self.assertIn(b"20,000 characters", self.analyze_text("a" * 20001).data)
        self.assertIn(b"10,000 characters", self.analyze_text(description="a" * 10001).data)

    def test_privacy_and_clear(self):
        marker = "RAW-PRIVATE-TEST-MARKER-12345"
        report = self.analyze_text("Python " + marker)
        practice = self.practice()
        with self.client.session_transaction() as sess:
            owner = sess["visitor_id"]
        with sqlite3.connect(DB_PATH) as conn:
            row = conn.execute(
                "SELECT extracted_text,result_json FROM analyses WHERE owner_id=?", (owner,)
            ).fetchone()
            self.assertEqual(row[0], "")
            self.assertNotIn(marker, row[1])
            attempt = conn.execute(
                "SELECT result_json FROM interviews WHERE owner_id=?", (owner,)
            ).fetchone()
            self.assertNotIn("A list is mutable;", attempt[0])
        stranger = app.test_client()
        stranger_token = self.get_token(stranger)
        self.assertEqual(stranger.get(report.request.path).status_code, 404)
        self.assertEqual(stranger.get(report.request.path + "/report.pdf").status_code, 404)
        self.assertEqual(stranger.get(practice.request.path).status_code, 404)
        stranger.post("/history/clear", data={"csrf_token": stranger_token})
        self.assertEqual(self.client.get(report.request.path).status_code, 200)
        self.client.post("/history/clear", data={"csrf_token": self.token})
        self.assertEqual(self.client.get(report.request.path).status_code, 404)
        self.assertEqual(self.client.get(practice.request.path).status_code, 404)

    def test_interview_load_and_evaluate(self):
        self.assertIn(b"tuple", self.client.get("/interview?role=Python+Developer").data)
        response = self.practice()
        self.assertIn(b"Interview feedback", response.data)
        self.assertIn(b"Review sample answer", response.data)
        self.assertIn(b"20%", response.data)
        self.assertIn(b"Python Developer", self.client.get("/history").data)
        self.assertIn(
            b"responsive", self.client.get("/interview?role=Frontend+Developer").data.lower()
        )

    def test_empty_interview(self):
        result = self.client.post(
            "/interview",
            data={"csrf_token": self.token, "role": "Python Developer", "action": "evaluate"},
            follow_redirects=True,
        )
        self.assertIn(b"Write at least one answer", result.data)

    def test_roadmap_checklist(self):
        report = self.analyze_text("Education Python Linux", role="DevOps Engineer")
        self.assertEqual(report.status_code, 200)
        path = "/roadmap?role=DevOps+Engineer"
        result = self.client.get(path)
        self.assertIn(b"0 of", result.data)
        result = self.client.post(
            "/roadmap/progress",
            data={
                "csrf_token": self.token,
                "role": "DevOps Engineer",
                "task": "docker",
                "completed": "1",
            },
            follow_redirects=True,
        )
        self.assertIn(b"1 of", result.data)
        self.assertIn(b"Mark incomplete: docker", result.data)
        stranger = app.test_client()
        self.assertNotIn(b"Mark incomplete: docker", stranger.get(path).data)
        result = self.client.post(
            "/roadmap/progress",
            data={
                "csrf_token": self.token,
                "role": "DevOps Engineer",
                "task": "docker",
                "completed": "0",
            },
            follow_redirects=True,
        )
        self.assertIn(b"0 of", result.data)
        invalid = self.client.post(
            "/roadmap/progress",
            data={
                "csrf_token": self.token,
                "role": "DevOps Engineer",
                "task": "fake",
                "completed": "1",
            },
        )
        self.assertEqual(invalid.status_code, 400)

    def test_csrf_and_headers(self):
        self.assertEqual(
            self.client.post("/history/clear", data={"csrf_token": "wrong"}).status_code, 400
        )
        response = self.client.get("/")
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertIn("default-src 'self'", response.headers["Content-Security-Policy"])

    def test_skill_boundaries_and_synonyms(self):
        skills = extract_skills("C++ JavaScript ReactJS Node.js sklearn PostgreSQL GitHub Actions")
        self.assertIn("c++", skills)
        self.assertNotIn("c", skills)
        self.assertNotIn("java", skills)
        for skill in ["react", "node.js", "scikit-learn", "sql", "ci/cd"]:
            self.assertIn(skill, skills)

    def test_model_score_ranges_and_role_coverage(self):
        result = analyze_resume("Python Flask SQL and Git", "Python Developer", "Python SQL Docker")
        self.assertEqual(len(result["recommendations"]), 8)
        self.assertEqual(result["selected"]["title"], "Python Developer")
        self.assertEqual(result["custom"]["coverage"], 67)
        self.assertEqual(result["score"], sum(x["points"] for x in result["breakdown"]))
        self.assertTrue(all(0 <= j["match"] <= 100 for j in result["recommendations"]))
        scores = [j["match"] for j in result["recommendations"]]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_roadmap_when_all_skills_present(self):
        weeks = build_roadmap("DevOps Engineer", JOB_MAP["DevOps Engineer"]["required"])
        self.assertEqual(sum(len(w["tasks"]) for w in weeks), 1)
        self.assertEqual(weeks[-1]["tasks"][0]["key"], "portfolio-project")

    def test_measurable_evidence(self):
        _, checks = score_resume("Added 12 automated tests for user flows", [])
        self.assertEqual(
            next(c for c in checks if c["label"] == "Measurable evidence")["points"], 10
        )

    def test_v1_database_migration(self):
        from unittest.mock import patch

        import app as application

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "legacy.db"
            with sqlite3.connect(path) as conn:
                conn.execute(
                    "CREATE TABLE analyses (id INTEGER PRIMARY KEY,owner_id TEXT NOT NULL,filename TEXT NOT NULL,extracted_text TEXT NOT NULL,skills TEXT NOT NULL,resume_score INTEGER NOT NULL,created_at TEXT NOT NULL)"
                )
                conn.execute(
                    "INSERT INTO analyses VALUES(1,'old-owner','legacy.pdf','','python',50,'2026-01-01')"
                )
            with (
                patch.object(application, "DB_PATH", path),
                patch.object(application, "DATA_DIR", Path(folder)),
            ):
                application.init_db()
                with sqlite3.connect(path) as conn:
                    self.assertEqual(
                        conn.execute("SELECT filename,result_json FROM analyses").fetchone(),
                        ("legacy.pdf", None),
                    )
                    self.assertIsNotNone(
                        conn.execute(
                            "SELECT name FROM sqlite_master WHERE name='interviews'"
                        ).fetchone()
                    )

    def test_empty_vocabulary_safe(self):
        result = analyze_resume("123 !", "", "the")
        self.assertEqual(result["custom"]["similarity"], 0)
        self.assertIsNone(result["custom"]["coverage"])

    def test_no_automatic_target_for_zero_evidence(self):
        report = self.analyze_text("123 !")
        self.assertIn(b"No clear match yet", report.data)
        self.assertEqual(self.client.get(report.request.path + "/report.pdf").status_code, 200)
        self.assertNotIn(b"0% match", self.client.get("/").data)

    def test_demo_does_not_change_personal_dashboard_or_plans(self):
        self.analyze_text("Python", role="Data Analyst")
        before = self.client.get("/").data
        demo = self.client.post(
            "/analyze",
            data={"csrf_token": self.token, "source": "demo", "role": "DevOps Engineer"},
            follow_redirects=True,
        )
        self.assertEqual(self.client.get("/").data, before)
        self.assertIn(b"Data Analyst</h2>", self.client.get("/roadmap").data)
        demo_id = demo.request.path.split("/")[-1]
        result = self.client.post(
            "/roadmap/progress",
            data={
                "csrf_token": self.token,
                "report": demo_id,
                "role": "DevOps Engineer",
                "task": "linux",
                "completed": "1",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Mark incomplete: linux", result.data)
        self.assertNotIn(
            b"Mark incomplete: linux", self.client.get("/roadmap?role=DevOps+Engineer").data
        )
        self.assertEqual(self.client.get("/compare").status_code, 302)

    def test_compare_versions_and_isolation(self):
        first = self.analyze_text("Python, Java").request.path.split("/")[-1]
        second = self.analyze_text("Education Projects: Python Flask SQL").request.path.split("/")[
            -1
        ]
        page = self.client.get("/compare?before=" + second + "&after=" + first)
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Newly detected", page.data)
        self.assertIn(b">flask</span>", page.data)
        self.assertIn(b">java</span>", page.data)
        stranger = app.test_client()
        alien = stranger.post(
            "/analyze",
            data={"source": "text", "resume_text": "Git", "csrf_token": self.get_token(stranger)},
            follow_redirects=True,
        )
        unknown = alien.request.path.split("/")[-1]
        self.assertEqual(
            self.client.get("/compare?before=" + unknown + "&after=" + first).status_code, 404
        )
        self.assertEqual(
            self.client.get("/compare?before=" + first + "&after=" + first).status_code, 302
        )

    def test_roadmap_stays_on_open_report(self):
        first = self.analyze_text("Python").request.path.split("/")[-1]
        self.analyze_text("Python AWS Docker Linux")
        report = self.client.get("/roadmap?role=DevOps+Engineer&report=" + first)
        self.assertIn(b"Mark complete: docker", report.data)
        self.assertNotIn(
            b"Mark complete: docker", self.client.get("/roadmap?role=DevOps+Engineer").data
        )
        self.assertEqual(app.test_client().get("/roadmap?report=" + first).status_code, 404)
        self.assertEqual(self.client.get("/roadmap?report=invalid").status_code, 400)

    def test_custom_plan_and_selective_delete(self):
        first = self.analyze_text("Python", description="Python Flask AWS").request.path.split("/")[
            -1
        ]
        second = self.analyze_text("Python", description="Python Flask Docker").request.path.split(
            "/"
        )[-1]
        role = "Custom job description"
        path = "/roadmap?role=Custom+job+description&report="
        result = self.client.post(
            "/roadmap/progress",
            data={
                "csrf_token": self.token,
                "report": first,
                "role": role,
                "task": "flask",
                "completed": "1",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Mark incomplete: flask", result.data)
        self.assertNotIn(b"Mark incomplete: flask", self.client.get(path + second).data)
        self.assertIn(b"Mark complete: docker", self.client.get(path + second).data)
        stranger = app.test_client()
        endpoint = "/history/resume/" + first + "/delete"
        self.assertEqual(
            stranger.post(endpoint, data={"csrf_token": self.get_token(stranger)}).status_code, 404
        )
        self.assertEqual(self.client.post(endpoint, data={}).status_code, 400)
        self.assertEqual(
            self.client.post(endpoint, data={"csrf_token": self.token}).status_code, 302
        )
        self.assertEqual(self.client.get(path + first).status_code, 404)
        self.assertEqual(self.client.get(path + second).status_code, 200)
        with sqlite3.connect(DB_PATH) as db:
            self.assertEqual(
                db.execute(
                    "SELECT COUNT(*) FROM roadmap_progress WHERE role=?",
                    ("report/" + first + "/" + role,),
                ).fetchone()[0],
                0,
            )

    def test_delete_one_interview(self):
        first = self.practice().request.path
        second = self.practice().request.path
        self.client.post("/history" + first + "/delete", data={"csrf_token": self.token})
        self.assertEqual(self.client.get(first).status_code, 404)
        self.assertEqual(self.client.get(second).status_code, 200)

    def test_interview_variants(self):
        result = evaluate_interview(
            "Python Developer", ["Lists are mutable, tuples are immutable.", "", "", "", ""]
        )
        self.assertEqual(result["results"][0]["score"], 100)
        self.assertEqual(result["score"], 20)

    def voice_data(self, **extras):
        fields = {
            "csrf_token": self.token,
            "role": "Python Developer",
            "level": "Foundation",
            "run": "a" * 32,
            "index": 0,
            "answer": "A list is mutable.",
        }
        return {**fields, **extras}

    def turn(self, **extras):
        return self.client.post("/voice/turn", data=self.voice_data(**extras))

    def test_voice_all_roles_and_difficulties(self):
        import voice

        for role, questions in voice.INTERVIEWS.items():
            for i, q in enumerate(questions):
                for level in voice.LEVELS:
                    self.assertIn(
                        q["q"],
                        self.turn(role=role, level=level, index=i, action="prompt").json["prompt"],
                    )
                item = self.turn(role=role, index=i).json
                self.assertIn(voice.SCENARIOS[role][i], item["followup"])
                self.assertEqual(item["engine"], "Guided")

    def test_voice_followup_and_export(self):
        first = self.turn(answer="A list is mutable. PRIVATE-ANSWER-153").json
        second = self.turn(previous=first["ticket"], answer="A tuple is immutable.").json
        self.assertIsNone(second["followup"])
        self.assertEqual(self.turn(previous=second["ticket"]).status_code, 400)
        fields = self.voice_data(review_0=second["ticket"], duration=75)
        result = self.client.post("/voice/finish", data=fields)
        path = result.json["url"]
        self.assertEqual(self.client.post("/voice/finish", data=fields).json["url"], path)
        page = self.client.get(path)
        self.assertIn(b"100%", page.data)
        self.assertIn(b"01:15", page.data)
        self.assertNotIn(b"PRIVATE-ANSWER-153", page.data)
        with sqlite3.connect(DB_PATH) as db:
            review = db.execute(
                "SELECT result_json FROM interviews WHERE id=?", (path.split("/")[-1],)
            ).fetchone()[0]
            self.assertNotIn("PRIVATE-ANSWER-153", review)
        with fitz.open(stream=self.client.get(path + "/report.pdf").data, filetype="pdf") as pdf:
            text = " ".join(p.get_text() for p in pdf)
        self.assertIn("Follow-up", text)
        self.assertIn("100%", text)
        self.assertEqual(app.test_client().get(path + "/report.pdf").status_code, 404)

    def test_voice_session_isolation_and_validation(self):
        ticket = self.turn().json["ticket"]
        other = app.test_client()
        fields = self.voice_data(csrf_token=self.get_token(other), review_0=ticket)
        self.assertEqual(other.post("/voice/finish", data=fields).status_code, 400)
        self.assertEqual(self.turn(previous=ticket, index=1).status_code, 400)
        self.assertEqual(self.turn(previous=ticket, run="b" * 32).status_code, 400)
        for bad in [
            {"csrf_token": "bad"},
            {"answer": " "},
            {"answer": "x" * 4001},
            {"index": 5},
            {"level": "unknown"},
            {"previous": "bad"},
        ]:
            self.assertEqual(self.turn(**bad).status_code, 400)
        self.assertEqual(self.client.post("/voice/finish", data=self.voice_data()).status_code, 400)

    def test_optional_coach_consent_quota_and_fallback(self):
        from unittest.mock import patch

        import voice

        with patch.dict(
            os.environ, {"GEMINI_API_KEY": "fake-secret-advanced", "GEMINI_DAILY_LIMIT": "1000"}
        ):
            html = self.client.get("/voice").data
            self.assertIn(b"Enable Gemini", html)
            self.assertNotIn(b"fake-secret-advanced", html)
            with patch.object(
                voice, "gemini_coach", return_value=("Try an example.", "Which type would you use?")
            ) as mocked:
                self.assertEqual(self.turn().json["engine"], "Guided")
                mocked.assert_not_called()
                self.assertEqual(self.turn(cloud="yes").json["engine"], "Gemini")
                mocked.side_effect = TimeoutError()
                self.assertEqual(self.turn(cloud="yes").json["engine"], "Guided")
                with patch.dict(os.environ, {"GEMINI_DAILY_LIMIT": "0"}):
                    self.assertEqual(self.turn(cloud="yes").json["engine"], "Guided")
                self.assertEqual(mocked.call_count, 2)

    def test_gemini_response_parser(self):
        import json
        from unittest.mock import patch

        import voice

        structured = json.dumps(
            {"feedback": "Explain the example.", "followup": "Why use a tuple?"}
        )
        body = {"candidates": [{"content": {"parts": [{"text": structured}]}}]}
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "synthetic"}),
            patch.object(
                voice, "urlopen", return_value=io.BytesIO(json.dumps(body).encode())
            ) as call,
        ):
            self.assertEqual(
                voice.gemini_coach({"answer": "Test"}), ("Explain the example.", "Why use a tuple?")
            )
            self.assertNotIn("synthetic", call.call_args.args[0].full_url)


if __name__ == "__main__":
    unittest.main()
