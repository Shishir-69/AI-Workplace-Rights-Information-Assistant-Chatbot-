---
title: WorkRights Guide
sdk: docker
app_port: 7860
---

# WorkRights Guide

WorkRights Guide is a responsive web chatbot for **general educational
information** about workplace policies and rights in India, defaulting to
Karnataka/Bengaluru. It is not a lawyer, does not represent users, and does not
give individualized legal advice or predict case outcomes.

## What it does

- Uses Google Gemini when `GEMINI_API_KEY` or `GOOGLE_API_KEY` is configured.
- Shows an **AI: Gemini** badge when a key is available. Without one it clearly
  shows **Offline demo** and returns retrieved knowledge-base information.
- Triage handles emergency, prompt-injection, and legal-representation requests
  before retrieval or model generation.
- Retrieval uses whole-word matching with common inflection endings, weighted
  multi-word terms, and up to two knowledge-base entries.
- Workplace questions with no matching entry still reach Gemini with an
  instruction to use only general, well-established points and recommend
  verification. Unmatched questions in offline mode say that the bot has no
  verified information.
- Gemini errors are reported by exception type rather than silently replaced
  by a canned answer.
- In-memory chat sessions retain at most eight turns, up to 500 sessions. The
  API applies a per-IP limit of 20 messages per minute.

## Architecture

```text
Browser (single static HTML/CSS/JS page)
  |  POST /api/chat
  v
Flask API: input validation, IP rate limit, in-memory session
  |
  v
Triage: emergency / injection / representation / off-topic
  |
  v
Whole-word JSON retrieval (top 2)
  |                    |
  | configured key     | no key
  v                    v
Gemini + context       Offline demo + retrieved KB text
  |                    |
  +-------- disclaimer + sources --------+
                     |
                     v
             Answer + route + mode
```

Conversation state is in memory only and is lost when the process restarts.
Production runs one Gunicorn worker to keep those in-memory sessions coherent.
Do not submit sensitive personal or employer-confidential information.

## Run locally (Windows PowerShell)

From the project directory:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Open `.env` in a local editor and replace the placeholder with your own
`GEMINI_API_KEY`. **Never commit or share `.env`; `.gitignore` excludes it.**
The model defaults to `gemini-2.5-flash`; `GEMINI_MODEL` in `.env` can override
it. Check Google AI Studio for the current model name and availability.

Run the app:

```powershell
python app.py
```

Open <http://127.0.0.1:8000>. When the key is loaded, the header badge should
read **AI: Gemini**. If it reads **Offline demo**, check that the `.env` file
is beside `app.py`, the key variable is spelled `GEMINI_API_KEY`, and restart
the app after changing the file. The health endpoint at
<http://127.0.0.1:8000/api/health> reports the current mode and model without
revealing the key.

Without a key, the web interface still runs in labelled offline demo mode.

## Tests

```powershell
python tests/test_cases.py
python -m unittest discover -s tests -p "test_api.py" -v
```

The first command checks offline routing, sources, safety language, disclaimers,
and out-of-knowledge behavior. The API tests use Flask's test client and verify
the health response, page serving, input validation, session handling, rate
limits, and distinct answers for three topics. These tests do not require a
Gemini key or send data to Google.

If a key is configured, make three generic live requests and verify their
answers differ:

```powershell
python tests/test_cases.py --live
```

The live test uses the wages, leave, and POSH topics with a one-second pause.
It can consume API quota. It reports an explicit skip if no key is configured.

## Deploy to Render

1. Push this repository to GitHub.
2. In Render, choose **New → Blueprint** and select the repository containing
   `render.yaml`.
3. Review the `workrights-guide` web service and deploy it. The Blueprint
   defines `/api/health` as its health check and runs one Gunicorn worker with
   four threads.
4. In the Render service's environment settings, add `GEMINI_API_KEY` as a
   secret value. Do not put the key in `render.yaml` or Git.
5. Optionally set `GEMINI_MODEL`; otherwise the app defaults to
   `gemini-2.5-flash`.
6. Open the Render URL. Confirm `/api/health` reports `"mode": "gemini"` and
   the page badge says **AI: Gemini**.

The in-memory session store is limited to one worker. Restarting or redeploying
the service clears sessions.

## Deploy to Hugging Face Spaces

1. Create a new Space and select **Docker** as its SDK.
2. Upload or push the repository contents, including `Dockerfile` and the
   Space metadata at the top of this README.
3. In Space **Settings → Variables and secrets**, add `GEMINI_API_KEY` as a
   secret. Optionally set `GEMINI_MODEL`.
4. Let the Space build the Docker image. The container listens on port `7860`.
5. Open the Space and verify the mode badge. Check `/api/health` if it reports
   **Offline demo** instead of **AI: Gemini**.

## API

- `GET /` — serves the chat page.
- `POST /api/chat` — accepts `{"message": "...", "session_id": "..."}` and
  returns `answer`, `route`, `sources`, `session_id`, and `mode`.
- `POST /api/reset` — clears a session and returns a fresh session ID.
- `GET /api/health` — returns service status, mode, and model name.

Messages must contain 1–1000 characters after validation. The service limits
each forwarded client IP to 20 messages per minute.

## Disclaimer

WorkRights Guide provides **general educational information only**. It is not
legal advice, does not create a lawyer-client relationship, does not represent
users, and cannot assess a specific case or predict an outcome. Verify current
details with official sources. For advice about a specific situation, consult
a qualified lawyer or contact NALSA at 15100 for information about free legal
aid.

The four Labour Codes took effect on 21 November 2025 and central rules were
notified in May 2026. State rules and existing state laws, including the
Karnataka Shops and Commercial Establishments Act, 1961, may differ or remain
relevant; the POSH Act, 2013 still applies. These transition-sensitive details
must be checked against current official notifications.

## Official sources

- [Ministry of Labour and Employment — Labour Codes and Central Rules](https://labour.gov.in/offerings/schemes-and-services/details/labour-codes-gzNzQzMtQWa)
- [Press Information Bureau — Labour Codes effective 21 November 2025](https://pib.gov.in/PressReleasePage.aspx?PRID=2192463&lang=2&reg=3)
- [India Code — Karnataka Shops and Commercial Establishments Act, 1961](https://www.indiacode.nic.in/handle/123456789/7609)
- [India Code — POSH Act, 2013](https://www.indiacode.gov.in/items/6497706b-d8a5-4486-a968-9975498de966)
- [Karnataka Labour Department](https://labour.karnataka.gov.in/)
- [Shram Suvidha](https://shramsuvidha.gov.in/)
- [NALSA — free legal aid helpline 15100](https://nalsa.gov.in/)
- [Emergency Response Support System — 112](https://www.112.gov.in/)
- [Tele-MANAS — 14416](https://telemanas.mohfw.gov.in/)
