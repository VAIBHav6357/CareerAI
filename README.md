# CareerAI 3.0 — AI Career & Placement Assistant

A complete B.Tech CSE(AI) career-readiness platform built with Python, Flask, SQLite, scikit-learn, PyMuPDF, Jinja, CSS and vanilla JavaScript. The project uses explainable NLP, deterministic scoring and optional Gemini coaching.

## Voice interview room

Open **Voice interview** from the navigation or visit `/voice`. The original written interview remains at `/interview`.

1. Select a role, difficulty and speech locale. Foundation uses the core question, Applied asks for an example, and Advanced adds a trade-off and a validation prompt.
2. Use Camera off to enable the optional self-preview. Select Start interview to begin the elapsed timer and hear the question. Replay repeats it.
3. Choose Speak, allow microphone access and answer. Select Stop mic, check the transcript, edit it as needed, then submit. You can also type directly.
4. Read your feedback or choose Read aloud. Each main answer unlocks one optional follow-up. Answer it or skip it and proceed.
5. Choose End & review to finish early, or complete all five questions. Only submitted responses count. The final report is available in History and as a PDF. Pausing stops the timer, speech and camera. Resume and turn devices back on when ready.
6. Submit the interview within four hours. Refreshing or leaving clears unsubmitted work. Signed turn results stay in the page until the final report is saved.

### Guided practice

Works without an AI key. It uses the existing bank of 40 technical questions and 40 related scenarios across eight roles. Follow-ups highlight missing concepts. Each numerical score counts detected rubric terms from the initial and follow-up answers together. This can reward keyword mentions even when the underlying reasoning is incorrect. Use the sample answers for a manual check.

### Optional Gemini coaching

To enable generated follow-ups and AI review, the service owner can set `GEMINI_API_KEY` as a server environment variable. With a configured key, the user must also select **Enable Gemini coaching** before starting. A host can override the default model `gemini-3.1-flash-lite` via `GEMINI_MODEL`. Do not put credentials in Git, browser scripts or chat.

The backend sends the submitted text, role, difficulty, question, reference answer and relevant prompt to Google's Gemini API. For follow-ups it sends the new answer with the follow-up question. The numerical score remains the same transparent rubric in both modes. Generated advice can be incorrect. Feedback can paraphrase answer content and is included in history and PDF reports. Avoid personal details. If the request times out, the model is unavailable or a limit is reached, the on-screen label identifies the guided fallback.

Provider quotas and fees may apply. The single-instance app limits coach requests to 20 per browser session and 80 total per UTC day by default. Set `GEMINI_DAILY_LIMIT` to lower the total. Request counters use a session identifier in SQLite. Clearing history leaves current usage counters intact. Ephemeral storage can reset these limits, so use provider controls and restrict access for a public deployment.

### Device check before a demonstration

Use a current browser with speech recognition on HTTPS or localhost. Browser support, voice availability and permissions vary. The app uses browser speech synthesis and recognition. The browser may process speech remotely. The camera is an optional local preview. The app never asks Flask to receive raw microphone or video recordings. It sends submitted text for scoring, and stores derived review information when you finish. This is a turn-based practice experience. Use the transcript for correcting recognition mistakes.

- Select DevOps Engineer and start. Listen for a Docker question. Replay it if necessary.
- Turn on the camera and verify you see yourself. Choose Speak and say a short answer. Confirm that stopping the mic leaves editable text.
- Submit, open the follow-up, then answer or skip it. End and review, download the PDF and check History.
- If speech input is unavailable, use the text box. If playback fails, read the displayed prompt and check the device voice settings. When camera permission is denied you can continue without video.
- With a configured key, opt in and verify the question review shows Gemini. If it says Guided, verify the model, network access, quota and API configuration.

The package was tested with Flask, Gunicorn and automated Chromium sessions using simulated camera/speech events and mock Gemini responses. Live microphone, speaker, camera and provider behavior require a device check. The interview font is a local subset of Lucide icons. Its license is in `static/fonts/LUCIDE-LICENSE.txt`.

Technical references  
https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition  
https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia  
https://ai.google.dev/api/generate-content  
https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite

## Previous improvements in 2.1

- History → Compare resumes shows the score difference by criterion and changes in detected skills. Analyze two personal resumes to try it.
- Demo reports remain available in History without changing your personal scores or roadmap progress.
- Open a saved report and use its roadmap link to plan from that exact resume. Paste a job description during analysis to build a plan from its detected requirements.
- Every role comparison can expand to show all detected and missing skills. A zero score across all roles leaves the automatic target blank.
- Delete individual reports from History. Deleting a resume also removes its custom and demo task progress. Standard role progress is shared across personal resumes, and Clear workspace history resets it.
- Mock interview scoring recognizes more word forms such as lists and tuples.

## Features

- Responsive dashboard, light/dark theme, and real progress charts from saved reviews.
- Resume analyzer: selectable-text PDF (up to 5 MB), pasted text, or built-in synthetic demo.
- Seven transparent resume completeness criteria, improvement checklist, recognized skill aliases and an eight-role matching engine.
- Custom job-description analysis with detected matching skills, keyword gaps and text similarity.
- Downloadable PDF report containing derived results, not the raw resume.
- Mock interview: 40 curated technical questions across eight roles, keyword-rubric coverage, targeted missing-concept feedback, and sample answers.
- Four-week learning roadmap using gaps from the chosen resume, practical project suggestions, and saved completion checkboxes.
- Browser-specific history for resume and interview reports; delete your own workspace history.
- Production WSGI server, health check, upload limits, CSRF-protected forms, and regression tests.

The sample job profiles are educational examples, not live jobs.

## Run locally

Use Python 3.12. On Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

On macOS/Linux:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000. SQLite and a local session signing key are created under `instance/`. If PowerShell blocks activation, use `.venv\Scripts\python.exe -m pip install -r requirements.txt` and `.venv\Scripts\python.exe app.py`.

The written tools and guided scoring work locally after dependency installation. Speech services and optional Gemini coaching may need internet access.

## Deployment and handoff

This source package contains no account credentials, database or connection to a specific repository.

1. Extract the archive. Copy the contents of the CareerAI_v3 folder into the repository root so that app.py, career.py and voice.py are at the top level. Keep data, static, templates and tests in their folders.
2. For a separate deployment, create a new repository and a Python web service connected to its branch. Generate a new secret for this instance. Use the settings below.
3. For an update, the existing service owner can back up the code and persistent database, copy the project contents into their checkout, review the changes, and push one commit. Keep the existing secret for session continuity. Use the same root directory, build command and start command.
4. Confirm /health returns HTTP 200 and open the dashboard. Try the demo and then analyze two personal test resumes to verify comparison.
5. If the upgrade needs to be rolled back, revert the update commit and redeploy. The schema migration adds columns and tables without removing previous records.

### Render configuration

| Setting | Value |
|---|---|
| Service | Web Service |
| Runtime | Python 3 |
| Root Directory | blank when app.py is at the repository root |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `gunicorn --config gunicorn.conf.py app:app` |
| Health Check | `/health` |
| PYTHON_VERSION | `3.12.12` (or supported 3.12 patch version) |
| SECRET_KEY | Keep your existing secure value; for a new service generate a random one |
| WEB_CONCURRENCY | `1` |

Generate a new secret only when needed: `python -c "import secrets; print(secrets.token_hex(32))"`. Never commit it. Use secure cookies on hosted HTTPS (the default in production). The hosting provider sets PORT. Keep a single running instance when using SQLite. Persistent history on Render requires a persistent writable disk or another durable database solution; free/ephemeral files may be cleared on service restart/redeploy. Set DATA_DIR to the writable persistent disk mount if available. Session cookies, data storage and the secret must remain valid to preserve browser history.

The app migrates existing v1 and v2 SQLite schemas on startup. Legacy resume entries remain accessible as scores only; the full detailed report requires re-analysis. v1 and v2 resume completeness scores use different rubrics so comparisons across versions are not exact.

## Docker (alternative)

```bash
docker build -t careerai-v3 .
docker volume create careerai-data
docker run --rm -p 8000:8000 -e SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')" -e COOKIE_SECURE=0 -v careerai-data:/app/instance careerai-v3
```

The example is for local HTTP testing. For public HTTPS hosting, omit COOKIE_SECURE=0 and supply a securely stored, stable secret. A bind-mounted data directory must be writable by UID 10001.

## Demo for a college viva

1. Open Resume analyzer and choose Try demo. Select DevOps Engineer, and optionally paste a sample JD mentioning Docker, Linux, AWS and Kubernetes.
2. Analyze. Discuss the completeness breakdown, eight role profiles, custom comparison and PDF export.
3. Open the roadmap for a role. Mark one milestone complete, refresh, and show that progress persists.
4. Open Mock interview. Choose a role, answer technical questions, and compare concept feedback with the sample answers.
5. Open History. Explain how each browser's signed session is used to isolate records.

## How the NLP/ML works

1. PyMuPDF extracts selectable text in memory. Pasted and demo text bypass extraction.
2. A canonical dictionary maps aliases such as ReactJS, PostgreSQL, sklearn and GitHub Actions to recognized skills using boundary-aware regular expressions.
3. The completeness score sums seven explicit criteria: readable content (15), education (15), projects (15), experience/activities (15), technical skills (20), measurable evidence (10) and contact/portfolio (10).
4. TF-IDF converts the resume and eight curated role descriptions into weighted word/bi-gram vectors. Cosine similarity compares vector direction, yielding a textual similarity percentage.
5. For a known role, match = 0.70 × detected required-skill coverage + 0.30 × textual similarity. Scores are rounded; they are not hiring probabilities.
6. The custom job description uses automatic skill-term detection. If no supported skill terms are detected, the comparison uses textual similarity alone.
7. Written interviews average five keyword scores. Voice reviews average submitted questions and combine the initial and follow-up concepts. Optional AI coaching adds written feedback.
8. Roadmap tasks are generated deterministically from missing skill requirements, grouped into three study weeks plus a fourth portfolio-project week. Progress is stored in SQLite.

## Privacy & limitations

- New raw resume files, extracted resume text, pasted text, raw job descriptions and raw interview answers are not retained by the app. Derived findings, filename, target role, timestamps and browser-specific progress are stored. Hosting infrastructure may have its own logging policies.
- Browser sessions are not user accounts; do not share a browser session with strangers. There is no cross-device synchronization, password login, automatic data-retention policy, or high-volume production moderation/rate limiting. Use synthetic resumes for public demos.
- Scanned-image PDFs and encrypted PDFs need OCR/unlocking outside this app.
- Skill detection and scoring are heuristic; they can miss context, synonyms, negation or competence. A custom description may mention optional rather than required skills. Always review the actual role requirements.
- A completeness score is not an industry-standard ATS score. Interview scores measure keyword coverage. They cannot determine factual correctness or communication ability.
- Roadmap weeks are suggested milestones, not a promise of mastery. Opening Roadmap from the navigation uses the latest personal resume. Report links use that specific resume. Standard role progress carries over between personal reports. Demo and custom plans each have independent progress.

## Tests

```bash
python -m unittest discover -s tests -v
```

The 31 unit and integration tests cover voice practice, session isolation, mock Gemini responses, follow-ups, interview PDF export, resume comparisons, selective deletion, demo isolation, historical roadmaps, custom learning plans, public pages and assets, PDF and text uploads, demo analysis, job comparison, report export, invalid/oversized files, user isolation, CSRF, interview feedback and roadmap progress.

## Project structure

```text
app.py                     Flask routes and persistence
voice.py                   Voice interview logic and optional Gemini client
career.py                  Scoring, skill matching, questions, roadmap logic
requirements.txt           Pinned Python dependencies
gunicorn.conf.py           Production server
Procfile / Dockerfile      Deployment configuration
templates/                 Jinja pages
static/css/                Responsive designs, themes and voice room
static/js/voice.js         Speech, preview, session controls and transcript
static/js/app.js           Theme, upload, navigation, interview UI
data/sample_resume_content.txt
tests/test_app.py
```
