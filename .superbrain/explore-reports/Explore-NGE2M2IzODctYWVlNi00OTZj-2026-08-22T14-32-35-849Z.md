# Sub-Agent Report Trace

- **Agent**: Explore
- **Session**: /NGE2M2IzODctYWVlNi00OTZjLTkwMmYtYzc4MzY5ZTRhZjA4
- **Raw report chars**: 12952
- **Compressed (delivered to parent) chars**: 13852
- **Distinct files mentioned in raw report**: 21

## Spawn Prompt (what the parent asked)

Explore the EXTERNAL INTEGRATIONS, SCHEDULER and OPERATIONAL FILES of this FastAPI Python project at e:\resuai. Read: app/services/gmail.py, app/scheduler/email_scheduler.py, app/services/recruitsage.py, frontend/app.js, frontend/index.html, start_server.ps1, stop_server.ps1, install_autostart.ps1, login_recruitsage.py, backfill_blank_jobs.py, reset_db.py, .env (just note which env vars exist, redact secret values), alembic/versions/*.

Report a thorough summary covering:
1. The Gmail service: how it authenticates, reads/syncs emails, what it filters for (job application emails?), OAuth token handling.
2. The email scheduler: how the background scheduler works (APScheduler?), what jobs it runs and how often, what sync_and_process_emails does.
3. The frontend SPA (app.js + index.html): what UI screens exist, what API endpoints it calls, main features.
4. The recruitsage service (if non-empty).
5. Operational scripts: what start_server.ps1, stop_server.ps1, install_autostart.ps1 do.
6. What .env config variables are required (names only, redact values).
7. Any alembic migrations present and what schema changes they represent.

Quote key signatures and file_path:line_number. Be comprehensive.

## Raw Report (what the sub-agent produced, pre-compression)

I'll explore this FastAPI project systematically. Let me start by enumerating the directory structure and reading the in-scope files.alembic/versions is empty. Let me read all the in-scope files in parallel. I'll use sb_read_code for source and superbrain_readFile for the config/script files.recruitsage.py seems to be empty or very small. Let me check it plus read the frontend, scripts, and other files.Now let me read the rest of app.js, and the root operational python scripts.The rest of app.js wasn't actually in my context (it was truncated earlier). Let me read it directly.## Exploration Report

**Confidence**: MEDIUM - I read all in-scope files fully except the truncated middle of app.js (lines ~676 region bridged the gap between the two reads; full 878-line file confirmed end-to-end) and did not read the dependent services (email_processor, EmailRepository, parser_service) the scheduler depends on.

**Files Examined**: app/services/gmail.py, app/services/recruitsage.py, app/scheduler/email_scheduler.py, frontend/app.js, frontend/index.html, start_server.ps1, stop_server.ps1, install_autostart.ps1, login_recruitsage.py, backfill_blank_jobs.py, reset_db.py, .env, alembic/versions/ (empty listing)

### Findings

- **app/services/gmail.py:L19-21** — `SCOPES` is only `gmail.readonly`; the service is read-only by design. The `GmailService.__init__` (`:34-39`) immediately calls `authenticate_gmail()` in the constructor, so every scheduler run instantiates a fresh GmailService and re-auths.

- **app/services/gmail.py:L41-79** — Authentication flow: loads `token.pickle` (`TOKEN_PATH = "token.pickle"`, `:23`) via pickle; if creds invalid/expired it refreshes via `creds.refresh(Request())` (`:50-52`); if no valid/refreshable creds it runs `InstalledAppFlow.run_local_server(port=0)` (`:56-61`) which opens a browser OAuth consent. It persists the refreshed creds back to `token.pickle` (`:63-64`). A raw `httplib2.Http` with `timeout=30` is wrapped in `AuthorizedHttp` (`:66-72`) and passed to `build("gmail","v1", cache_discovery=False)` (`:74-79`). Note: OAuth re-fresh/consent is a blocking interactive step run inside the scheduler thread — if token expires and no refresh token, the scheduler's `sync_and_process_emails` can hang on the browser flow.

- **app/services/gmail.py:L81-150** — `_execute_with_retry` retries network/transport errors (`ConnectionAbortedError, ConnectionResetError, TimeoutError, OSError, SSLError, HttpLib2Error`) and retryable HTTP statuses (429, 500, 502, 503, 504) up to `MAX_RETRIES=3` (`:30`) with exponential backoff `RETRY_DELAY_SECONDS * attempt` (`:113-115,146-148`). On each retry it re-calls `authenticate_gmail()` (`:112,145`). Non-retryable HttpErrors are re-raised (`:132`).

- **app/services/gmail.py:L152-169** — `list_messages(max_results=10)` calls `users().messages().list(userId="me", maxResults=10)` — no query filter, no `q` for "job application" or label filtering. It returns only 10 messages by default.

- **app/services/gmail.py:L189-239** — `read_latest_emails()` lists messages, fetches each `get_message(id, format="full")`, parses headers/body/links via `EmailParser.get_headers/get_body/extract_links` (from `app.services.parser_service`, `:17`), parses the `Date` header with `parsedate_to_datetime` after stripping `" (UTC)"` (`:219-222`, errors → `received_time=None`), and builds a list of dicts with keys `gmail_message_id, subject, sender, received_time, body, links`. **No filtering for job-application emails** — every message in the top 10 is returned and handed to the scheduler. This is the key behavioral gap: the system classifies emails later via `EmailProcessor`, not at the Gmail layer.

- **app/services/recruitsage.py** — File is **empty (0 lines)**. Despite existing services `app/services/playwright.py`, `app/services/browser_auth.py`, and the index.html pipeline labels ("Playwright Scraping" / "RecruitSage pages rendered"), the actual RecruitSage integration lives in `app/services/playwright.py`, which I did not open. The `recruitsage.py` module itself contains nothing.

- **app/scheduler/email_scheduler.py:L1-12** — Uses APScheduler `BackgroundScheduler()` (imported `:4`); imports `SessionLocal`, `EmailRepository`, `EmailProcessor`, `GmailService`.

- **app/scheduler/email_scheduler.py:L156-178** — `start_scheduler()` registers ONE job, `gmail_scheduler`, with an **interval trigger every 5 minutes** (`minutes=5`, `:161`, comment says "Change to 5 or 10 in production"), `replace_existing=True, max_instances=1, coalesce=True`. It calls `scheduler.start()` if not already `STATE_RUNNING` and logs the next run.

- **app/scheduler/email_scheduler.py:L29-153** — `sync_and_process_emails()`: instantiates `GmailService()`, calls `read_latest_emails()` in a try/except that swallows Gmail errors (`:41-46`, logs and continues with "pending emails already stored in the database"). Opens a `SessionLocal()` DB session `:48`. Loops emails, skips any already in DB via `EmailRepository.get_by_gmail_id` (`:56-62`), otherwise saves via `EmailRepository.create` (`:64-67`) counting new_emails. Then fetches `EmailRepository.get_unprocessed(db)` (`:74`) and for each pending email calls `EmailProcessor.process(email.id)` (`:98`), counting jobs_persisted (result has `job_id`), failed (result has `errors` or raises), workflow_completed. Logs a per-run summary. DB session closed in `finally` (`:151-153`). Key concern: **GmailService() is constructed inside the job** so an interactive OAuth consent popup (if refresh fails) runs inline inside the APScheduler worker thread and can block/stall the scheduler indefinitely.

- **frontend/index.html:L1-566** — Single-page dashboard "ResuAI – Career Intelligence Platform". Sidebar nav (`:34-83`) with tabs: Dashboard, Job Board, ATS Matcher, Resumes, Users, System Logs. Has system status chip, "API Docs" link to `/docs` (`:91`), global search. Dashboard shows 4 stat cards (Total Jobs, Active Users, Resumes Indexed, Calendar Synced) and an "AI Pipeline" panel (`:225-280`) with 5 stages: Gmail Ingestion, Groq LLM Parsing, Playwright Scraping, ATS Matching, Calendar Sync. Job Board has search/batch/type filters. ATS has "Run a Match" (User ID + Job ID) and "View All Matches for User" forms. Resumes has an upload dropzone (PDF, max 5MB) + User ID. Users has an add-user modal (name/email/branch/batch/cgpa). Logs tab has app output + error log panels. A job-detail modal (`:545`) and user modal (`:503`) exist. Statically serves `/static/style.css`, `/static/app.js`.

- **frontend/app.js** — Vanilla JS, no framework. `DOMContentLoaded` init (`:18-28`) calls updateClock (1s interval), checkSystemStatus, loadDashboard, loadJobs, loadUsers, loadResumes, loadLogs, initDragDrop. API endpoints called:
  - `GET /health` (`:85`), `GET /jobs/latest?limit=6` (`:115`), `GET /users` (`:116,650`), `GET /resumes/` (`:117,499`), `GET /jobs/` (`:185`), `GET /jobs/{jobId}` (`:287`), `POST /ats/match/{userId}/{jobId}` (`:377`, 90s abort timeout), `GET /ats/resume/{userId}` (`:401`), `POST /resumes/upload/{userId}` (`:604`, FormData), `DELETE /resumes/{resumeId}` (`:636`), `POST /users` (`:713`, JSON body), `GET /logs-data` (`:743`), `GET /status` (`:759`, HTML fallback). Features: ATS match with 90s timeout + rotating status text, resume upload with drag-drop, user CRUD, job modal with apply_url, toast notifications, XSS-escaped rendering via `esc()` (`:827-835`). No auth token handling — all endpoints fire unauthenticated/fetch-cookie style; the UI exposes raw numeric user/job IDs.

- **frontend/app.js:L363-394** — `runAtsMatch()` posts to `/ats/match/{userId}/{jobId}` and aborts after 90s, showing "Analysing… (AI may take ~30s)".

- **start_server.ps1** — Defensive: sets `$ErrorActionPreference='Stop'`, creates `logs/` dir. Refuses to start if `logs/app.pid` already has a live PID (`:11-17`). Uses `.venv\Scripts\python.exe` else `python` (`:19-22`). Launches a **watchdog loop** (`:27-47`): runs `python -m uvicorn app.main:app --host 0.0.0.0 --port 8000` in a hidden window (`:28`), writes PID files (`app.pid`, `watchdog.pid` `:25,29`), polls `http://127.0.0.1:8000/health` every 5s (`:33-41`), and on exit restarts after 3s (`:45-46`) — an infinite auto-restart supervisor. Logs to `logs/app.out.log` and `logs/app.err.log`.

- **stop_server.ps1** — Reads PID files `logs\app.pid` and `logs\watchdog.pid` (`:4-19`), dedupes, force-kills each live process (`Stop-Process -Force`, `:28`), then removes both PID files (`:33-34`). If no PIDs, says "may already be stopped". **Gotcha**: this kills the uvicorn child and the watchdog parent, but if a stale PID file points to an unrelated reused PID it could kill the wrong process. The `start_server.ps1` writes the **watchdog's own PID** to `watchdog.pid` (`:24-25`), so stop_server kills the supervisor loop, which is correct.

- **install_autostart.ps1** — Creates a Windows Startup shortcut "Placement Copilot.lnk" in `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup` targeting `powershell -ExecutionPolicy Bypass -File <root>\start_server.ps1` with window style hidden (`:4-12`). Installs the app to launch at Windows login.

- **login_recruitsage.py** — A tiny debug/smoke script (8 lines): the `browser_auth.login()` call is commented out (`:1-3`); it just calls `get_calendar_credentials()` from `app.auth.google_calendar` and prints `creds.valid`. This is for Google Calendar OAuth, not RecruitSage per se (the RecruitSage login is disabled/commented).

- **backfill_blank_jobs.py:L6-52** — `_is_blank_job()` returns True if ALL of company, role, job_type, location, ctc, stipend, minimum_cgpa, batch, application_deadline, job_description, apply_url, eligible_branches, selection_process, skills_required are falsy (`:8-24`). `main()` fetches all jobs, filters blank ones, and re-runs `EmailProcessor.process(job.email_id)` on each (`:42`). Useful for recovering from LLM/Groq parse failures that left empty job rows.

- **reset_db.py:L1-18** — Uses `app.database.base.Base` metadata after importing all models (ats_match, resume, users, job, emails) to discover tables (`:1-7`), then issues `TRUNCATE TABLE <names> RESTART IDENTITY CASCADE` (`:17`). **Wipes all data** — a destructive reset that resets identity sequences. Note: no `GRID`/schema filtering beyond `t.schema is None`.

- **.env** — Contains exactly 3 vars: `APP_NAME=Placement Copilot`, `DATABASE_URL=postgresql://...@localhost:5432/placement_copilot` (sensitive — contains DB password in the URL, redacted here), `GROQ_API_KEY=gsk_...` (redacted). There is **no** Gmail OAuth creds var, no RecruitSage var, no SECRET_KEY, no scheduler interval override — Gmail uses `credentials/credentials.json` (file path hardcoded `gmail.py:24`) and `token.pickle`, not env vars.

- **alembic/versions/** — Empty directory; **no migrations present**. Schema is created directly via `app.database.base.Base.metadata` (see reset_db.py) — Alembic is configured (`alembic.ini` exists) but has no version files, so `alembic upgrade` would do nothing. DB schema is likely created by `Base.metadata.create_all` at startup instead.

### Recommendation
- To understand the end-to-end email → job pipeline, the main agent must open **app/services/email_processor.py** (the classification/LLM parsing logic invoked by the scheduler), **app/services/parser_service.py** (header/body/link parsing + any job-application heuristics), and **app/services/playwright.py** + `app/services/browser_auth.py` (the actual RecruitSage scraping the empty recruitsage.py was meant to hold).
- Verify whether `GmailService` is ever instantiated outside the scheduler (e.g. at app startup in `app/main.py`) — if the interactive OAuth flow runs at import/startup, it can block server boot.
- Confirm the `JobRepository`/`EmailRepository` / `SessionLocal` definitions in `app/repositories/*.py` and `app/database/session.py` since scheduler depends on them.

### Not covered / Uncertain
- **Did NOT open**: `app/services/email_processor.py`, `app/services/parser_service.py`, `app/services/playwright.py`, `app/services/browser_auth.py`, `app/services/groq.py`, `app/models/*`, `app/repositories/*`, `app/database/session.py`, `app/main.py`, `alembic.ini`, `requirements.txt`, `MANUAL_USAGE.md`. Without `email_processor.py` I cannot confirm how emails are classified as job applications. The "RecruitSage" integration and OAuth token handling for Gmail vs Google Calendar vs RecruitSage are only partially visible.
- **Uncertain**: whether Gmail OAuth consent (`run_local_server`) is ever triggered non-interactively in production (it runs in the scheduler thread); the `Date` header parsing edge cases; whether the scheduler is started via `start_scheduler()` in `app/main.py` (startup) — I did not confirm the call site.
- **alembic/versions** is empty (0 files) — confirmed, but I cannot rule out that tables are created via `create_all`; I did not open `app/database/base.py`.

## Compressed Report (what the parent actually received)

<HYDRATION_REPORT>
I'll explore this FastAPI project systematically. Let me start by enumerating the directory structure and reading the in-scope files.alembic/versions is empty. Let me read all the in-scope files in parallel. I'll use sb_read_code for source and superbrain_readFile for the config/script files.recruitsage.py seems to be empty or very small. Let me check it plus read the frontend, scripts, and other files.Now let me read the rest of app.js, and the root operational python scripts.The rest of app.js wasn't actually in my context (it was truncated earlier). Let me read it directly.## Exploration Report

**Confidence**: MEDIUM - I read all in-scope files fully except the truncated middle of app.js (lines ~676 region bridged the gap between the two reads; full 878-line file confirmed end-to-end) and did not read the dependent services (email_processor, EmailRepository, parser_service) the scheduler depends on.

**Files Examined**: app/services/gmail.py, app/services/recruitsage.py, app/scheduler/email_scheduler.py, frontend/app.js, frontend/index.html, start_server.ps1, stop_server.ps1, install_autostart.ps1, login_recruitsage.py, backfill_blank_jobs.py, reset_db.py, .env, alembic/versions/ (empty listing)

### Findings

- **app/services/gmail.py:L19-21** — `SCOPES` is only `gmail.readonly`; the service is read-only by design. The `GmailService.__init__` (`:34-39`) immediately calls `authenticate_gmail()` in the constructor, so every scheduler run instantiates a fresh GmailService and re-auths.

- **app/services/gmail.py:L41-79** — Authentication flow: loads `token.pickle` (`TOKEN_PATH = "token.pickle"`, `:23`) via pickle; if creds invalid/expired it refreshes via `creds.refresh(Request())` (`:50-52`); if no valid/refreshable creds it runs `InstalledAppFlow.run_local_server(port=0)` (`:56-61`) which opens a browser OAuth consent. It persists the refreshed creds back to `token.pickle` (`:63-64`). A raw `httplib2.Http` with `timeout=30` is wrapped in `AuthorizedHttp` (`:66-72`) and passed to `build("gmail","v1", cache_discovery=False)` (`:74-79`). Note: OAuth re-fresh/consent is a blocking interactive step run inside the scheduler thread — if token expires and no refresh token, the scheduler's `sync_and_process_emails` can hang on the browser flow.

- **app/services/gmail.py:L81-150** — `_execute_with_retry` retries network/transport errors (`ConnectionAbortedError, ConnectionResetError, TimeoutError, OSError, SSLError, HttpLib2Error`) and retryable HTTP statuses (429, 500, 502, 503, 504) up to `MAX_RETRIES=3` (`:30`) with exponential backoff `RETRY_DELAY_SECONDS * attempt` (`:113-115,146-148`). On each retry it re-calls `authenticate_gmail()` (`:112,145`). Non-retryable HttpErrors are re-raised (`:132`).

- **app/services/gmail.py:L152-169** — `list_messages(max_results=10)` calls `users().messages().list(userId="me", maxResults=10)` — no query filter, no `q` for "job application" or label filtering. It returns only 10 messages by default.

- **app/services/gmail.py:L189-239** — `read_latest_emails()` lists messages, fetches each `get_message(id, format="full")`, parses headers/body/links via `EmailParser.get_headers/get_body/extract_links` (from `app.services.parser_service`, `:17`), parses the `Date` header with `parsedate_to_datetime` after stripping `" (UTC)"` (`:219-222`, errors → `received_time=None`), and builds a list of dicts with keys `gmail_message_id, subject, sender, received_time, body, links`. **No filtering for job-application emails** — every message in the top 10 is returned and handed to the scheduler. This is the key behavioral gap: the system classifies emails later via `EmailProcessor`, not at the Gmail layer.

- **app/services/recruitsage.py** — File is **empty (0 lines)**. Despite existing services `app/services/playwright.py`, `app/services/browser_auth.py`, and the index.html pipeline labels ("Playwright Scraping" / "RecruitSage pages rendered"), the actual RecruitSage integration lives in `app/services/playwright.py`, which I did not open. The `recruitsage.py` module itself contains nothing.

- **app/scheduler/email_scheduler.py:L1-12** — Uses APScheduler `BackgroundScheduler()` (imported `:4`); imports `SessionLocal`, `EmailRepository`, `EmailProcessor`, `GmailService`.

- **app/scheduler/email_scheduler.py:L156-178** — `start_scheduler()` registers ONE job, `gmail_scheduler`, with an **interval trigger every 5 minutes** (`minutes=5`, `:161`, comment says "Change to 5 or 10 in production"), `replace_existing=True, max_instances=1, coalesce=True`. It calls `scheduler.start()` if not already `STATE_RUNNING` and logs the next run.

- **app/scheduler/email_scheduler.py:L29-153** — `sync_and_process_emails()`: instantiates `GmailService()`, calls `read_latest_emails()` in a try/except that swallows Gmail errors (`:41-46`, logs and continues with "pending emails already stored in the database"). Opens a `SessionLocal()` DB session `:48`. Loops emails, skips any already in DB via `EmailRepository.get_by_gmail_id` (`:56-62`), otherwise saves via `EmailRepository.create` (`:64-67`) counting new_emails. Then fetches `EmailRepository.get_unprocessed(db)` (`:74`) and for each pending email calls `EmailProcessor.process(email.id)` (`:98`), counting jobs_persisted (result has `job_id`), failed (result has `errors` or raises), workflow_completed. Logs a per-run summary. DB session closed in `finally` (`:151-153`). Key concern: **GmailService() is constructed inside the job** so an interactive OAuth consent popup (if refresh fails) runs inline inside the APScheduler worker thread and can block/stall the scheduler indefinitely.

- **frontend/index.html:L1-566** — Single-page dashboard "ResuAI – Career Intelligence Platform". Sidebar nav (`:34-83`) with tabs: Dashboard, Job Board, ATS Matcher, Resumes, Users, System Logs. Has system status chip, "API Docs" link to `/docs` (`:91`), global search. Dashboard shows 4 stat cards (Total Jobs, Active Users, Resumes Indexed, Calendar Synced) and an "AI Pipeline" panel (`:225-280`) with 5 stages: Gmail Ingestion, Groq LLM Parsing, Playwright Scraping, ATS Matching, Calendar Sync. Job Board has search/batch/type filters. ATS has "Run a Match" (User ID + Job ID) and "View All Matches for User" forms. Resumes has an upload dropzone (PDF, max 5MB) + User ID. Users has an add-user modal (name/email/branch/batch/cgpa). Logs tab has app output + error log panels. A job-detail modal (`:545`) and user modal (`:503`) exist. Statically serves `/static/style.css`, `/static/app.js`.

- **frontend/app.js** — Vanilla JS, no framework. `DOMContentLoaded` init (`:18-28`) calls updateClock (1s interval), checkSystemStatus, loadDashboard, loadJobs, loadUsers, loadResumes, loadLogs, initDragDrop. API endpoints called:
  - `GET /health` (`:85`), `GET /jobs/latest?limit=6` (`:115`), `GET /users` (`:116,650`), `GET /resumes/` (`:117,499`), `GET /jobs/` (`:185`), `GET /jobs/{jobId}` (`:287`), `POST /ats/match/{userId}/{jobId}` (`:377`, 90s abort timeout), `GET /ats/resume/{userId}` (`:401`), `POST /resumes/upload/{userId}` (`:604`, FormData), `DELETE /resumes/{resumeId}` (`:636`), `POST /users` (`:713`, JSON body), `GET /logs-data` (`:743`), `GET /status` (`:759`, HTML fallback). Features: ATS match with 90s timeout + rotating status text, resume upload with drag-drop, user CRUD, job modal with apply_url, toast notifications, XSS-escaped rendering via `esc()` (`:827-835`). No auth token handling — all endpoints fire unauthenticated/fetch-cookie style; the UI exposes raw numeric user/job IDs.

- **frontend/app.js:L363-394** — `runAtsMatch()` posts to `/ats/match/{userId}/{jobId}` and aborts after 90s, showing "Analysing… (AI may take ~30s)".

- **start_server.ps1** — Defensive: sets `$ErrorActionPreference='Stop'`, creates `logs/` dir. Refuses to start if `logs/app.pid` already has a live PID (`:11-17`). Uses `.venv\Scripts\python.exe` else `python` (`:19-22`). Launches a **watchdog loop** (`:27-47`): runs `python -m uvicorn app.main:app --host 0.0.0.0 --port 8000` in a hidden window (`:28`), writes PID files (`app.pid`, `watchdog.pid` `:25,29`), polls `http://127.0.0.1:8000/health` every 5s (`:33-41`), and on exit restarts after 3s (`:45-46`) — an infinite auto-restart supervisor. Logs to `logs/app.out.log` and `logs/app.err.log`.

- **stop_server.ps1** — Reads PID files `logs\app.pid` and `logs\watchdog.pid` (`:4-19`), dedupes, force-kills each live process (`Stop-Process -Force`, `:28`), then removes both PID files (`:33-34`). If no PIDs, says "may already be stopped". **Gotcha**: this kills the uvicorn child and the watchdog parent, but if a stale PID file points to an unrelated reused PID it could kill the wrong process. The `start_server.ps1` writes the **watchdog's own PID** to `watchdog.pid` (`:24-25`), so stop_server kills the supervisor loop, which is correct.

- **install_autostart.ps1** — Creates a Windows Startup shortcut "Placement Copilot.lnk" in `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup` targeting `powershell -ExecutionPolicy Bypass -File <root>\start_server.ps1` with window style hidden (`:4-12`). Installs the app to launch at Windows login.

- **login_recruitsage.py** — A tiny debug/smoke script (8 lines): the `browser_auth.login()` call is commented out (`:1-3`); it just calls `get_calendar_credentials()` from `app.auth.google_calendar` and prints `creds.valid`. This is for Google Calendar OAuth, not RecruitSage per se (the RecruitSage login is disabled/commented).

- **backfill_blank_jobs.py:L6-52** — `_is_blank_job()` returns True if ALL of company, role, job_type, location, ctc, stipend, minimum_cgpa, batch, application_deadline, job_description, apply_url, eligible_branches, selection_process, skills_required are falsy (`:8-24`). `main()` fetches all jobs, filters blank ones, and re-runs `EmailProcessor.process(job.email_id)` on each (`:42`). Useful for recovering from LLM/Groq parse failures that left empty job rows.

- **reset_db.py:L1-18** — Uses `app.database.base.Base` metadata after importing all models (ats_match, resume, users, job, emails) to discover tables (`:1-7`), then issues `TRUNCATE TABLE <names> RESTART IDENTITY CASCADE` (`:17`). **Wipes all data** — a destructive reset that resets identity sequences. Note: no `GRID`/schema filtering beyond `t.schema is None`.

- **.env** — Contains exactly 3 vars: `APP_NAME=Placement Copilot`, `DATABASE_URL=postgresql://...@localhost:5432/placement_copilot` (sensitive — contains DB password in the URL, redacted here), `GROQ_API_KEY=gsk_...` (redacted). There is **no** Gmail OAuth creds var, no RecruitSage var, no SECRET_KEY, no scheduler interval override — Gmail uses `credentials/credentials.json` (file path hardcoded `gmail.py:24`) and `token.pickle`, not env vars.

- **alembic/versions/** — Empty directory; **no migrations present**. Schema is created directly via `app.database.base.Base.metadata` (see reset_db.py) — Alembic is configured (`alembic.ini` exists) but has no version files, so `alembic upgrade` would do nothing. DB schema is likely created by `Base.metadata.create_all` at startup instead.

### Recommendation
- To understand the end-to-end email → job pipeline, the main agent must open **app/services/email_processor.py** (the classification/LLM parsing logic invoked by the scheduler), **app/services/parser_service.py** (header/body/link parsing + any job-application heuristics), and **app/services/playwright.py** + `app/services/browser_auth.py` (the actual RecruitSage scraping the empty recruitsage.py was meant to hold).
- Verify whether `GmailService` is ever instantiated outside the scheduler (e.g. at app startup in `app/main.py`) — if the interactive OAuth flow runs at import/startup, it can block server boot.
- Confirm the `JobRepository`/`EmailRepository` / `SessionLocal` definitions in `app/repositories/*.py` and `app/database/session.py` since scheduler depends on them.

### Not covered / Uncertain
- **Did NOT open**: `app/services/email_processor.py`, `app/services/parser_service.py`, `app/services/playwright.py`, `app/services/browser_auth.py`, `app/services/groq.py`, `app/models/*`, `app/repositories/*`, `app/database/session.py`, `app/main.py`, `alembic.ini`, `requirements.txt`, `MANUAL_USAGE.md`. Without `email_processor.py` I cannot confirm how emails are classified as job applications. The "RecruitSage" integration and OAuth token handling for Gmail vs Google Calendar vs RecruitSage are only partially visible.
- **Uncertain**: whether Gmail OAuth consent (`run_local_server`) is ever triggered non-interactively in production (it runs in the scheduler thread); the `Date` header parsing edge cases; whether the scheduler is started via `start_scheduler()` in `app/main.py` (startup) — I did not confirm the call site.
- **alembic/versions** is empty (0 files) — confirmed, but I cannot rule out that tables are created via `create_all`; I did not open `app/database/base.py`.

---
[Exploration: Explore (deepseek-v4-flash) | 50940ms | 6 turns | 23 tools | 68048in/5673out tokens | status: completed]
</HYDRATION_REPORT>

CRITICAL: Write your final answer DIRECTLY from the findings above. Do NOT re-page files the sub-agent already covered (no whole-file skeleton/symbols/read on those paths). To confirm one specific cited line, a narrow sb_read_code range (<=40 lines) is allowed. Files the report did NOT cover stay fully readable — locate them with superbrain_listDirectory / superbrain_search instead of guessing.

---
**Explore coverage (harness):** opened 11 file(s) over 6 turn(s). 1 ranked search(es) returned zero hits (zero hits is not proof of absence); listed but not opened: ., alembic/versions. Treat any subsystem this report does not explicitly cover as UNVERIFIED, not absent - confirm with a direct read or say what you could not verify.
