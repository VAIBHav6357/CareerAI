# CareerAI 3.0

## Run it locally with Python 3.12

Open a terminal inside the extracted folder containing app.py.

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe app.py
```

**macOS or Linux**

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

Open http://localhost:5000/voice in a supported browser. Click Start interview, then Speak. Stop the mic to review the transcript and submit it. Guided practice works without an API key.

## For the hosting account owner

Deploy the folder contents together. Keep app.py, career.py and voice.py in the repository root, and preserve the templates, static and data folders. The existing Gunicorn command works with this release.

- Build with `pip install -r requirements.txt`.
- Start with `gunicorn --config gunicorn.conf.py app:app`.
- Keep a stable random SECRET_KEY of at least 32 characters on the host.
- Set GEMINI_API_KEY only if you want optional generated feedback. Users can then enable Gemini before starting a session. Provider charges may apply.
- Visit /health, then /voice. Read README.md for the full deployment and device checklist.
