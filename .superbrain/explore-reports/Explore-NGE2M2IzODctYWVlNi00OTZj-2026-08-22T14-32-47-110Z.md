# Sub-Agent Report Trace

- **Agent**: Explore
- **Session**: /NGE2M2IzODctYWVlNi00OTZjLTkwMmYtYzc4MzY5ZTRhZjA4
- **Raw report chars**: 16680
- **Compressed (delivered to parent) chars**: 17518
- **Distinct files mentioned in raw report**: 41

## Spawn Prompt (what the parent asked)

Explore the API LAYER and BUSINESS SERVICES of this FastAPI Python project at e:\resuai. Read ALL files in app/api/ (ats.py, calendar.py, dashboard.py, jobs.py, resume.py, users.py) and these services in app/services/: ats_matching.py, resume_service.py, resume_parser_service.py, playwright.py, browser_auth.py, service_container.py, temp.py, calendar_service.py, calendar_sync_service.py. Also read app/auth/google_calendar.py.

Report a thorough summary covering:
1. Every API endpoint: HTTP method, path, request/response schemas, which repository/service it calls, purpose.
2. The ATS matching service: how resume-vs-job matching works, what algorithms/LLM it uses, what it returns.
3. Resume upload/parsing flow (resume_service, resume_parser_service): how PDFs are parsed, what data is extracted.
4. The playwright service: how it drives a browser, what it scrapes, headless config.
5. The browser_auth service and how calendar auth works (google_calendar.py).
6. The ServiceContainer: what services it initializes.
7. calendar_service and calendar_sync_service: what calendar operations they perform.

Quote key signatures (file_path:line_number). Be comprehensive.

## Raw Report (what the sub-agent produced, pre-compression)

I'll read all the required files in parallel batches.The dashboard.py file is empty. Let me read the GroqService (the actual LLM used for ATS matching and resume parsing) and relevant schemas to fully describe the algorithms and return types.Let me check the ATS prompt and how the app initializes services and routers.I have comprehensive coverage of all requested files plus the supporting Groq service, ATS prompt/schema, repository, and main.py. Here is the full report.

## Exploration Report

**Confidence**: HIGH — read every named file in full plus the Groq LLM service, ATS prompt/schema, ATSMatch repository, and `main.py` (router registration + startup init).

**Files Examined**: `app/api/{ats,calendar,dashboard,jobs,resume,users}.py`, `app/services/{ats_matching,resume_service,resume_parser_service,playwright,browser_auth,service_container,temp,calendar_service,calendar_sync_service,groq}.py`, `app/auth/google_calendar.py`, `app/schemas/ats_match.py`, `app/schemas/resume.py`, `app/prompts/ats_prompt.py`, `app/repositories/ats_match.py`, `app/main.py`.

**Key Tool Path**: listDirectory → readFiles → groq/schema/prompt/main reads.

---

### 1. API Endpoints (all routers registered in `main.py:45-49`; no auth/security middleware on any route)

**`app/api/users.py`** — prefix `/users`, repo `UserRepository`:
- `POST /users` (`users.py:18`) → body `UserCreate`, resp `UserResponse`; 409 if email exists; creates user via `UserRepository.create`.
- `GET /users` (`users.py:36`) → resp `list[UserResponse]`; `get_all`.
- `GET /users/{user_id}` (`users.py:47`) → `get`; 404 if missing.
- `PUT /users/{user_id}` (`users.py:67`) → body `UserUpdate`, resp `UserResponse`; `update`; 404 if missing.

**`app/api/resume.py`** — prefix `/resumes`, repo `ResumeRepository` + services:
- `GET /resumes/` (`resume.py:23`) → `list[ResumeResponse]`; `get_all`.
- `GET /resumes/{resume_id}` (`resume.py:35`) → `ResumeResponse`; `get_by_id`; 404.
- `DELETE /resumes/{resume_id}` (`resume.py:59`) → `delete`; 404.
- `POST /resumes/upload/{user_id}` (`resume.py:85`) → multipart `file: UploadFile`, `ResumeService.save_resume` then create-or-update record, `ResumeService.extract_text`, `update_resume_text`, `ResumeParserService.parse_resume(force=True)`, then `ATSMatchingService.recompute_for_user` (see Finding #1). Only `save_resume`'s `ValueError` is caught (→400); downstream `extract_text`/parse errors are not fully handled (see #2).
- `POST /resumes/extract/{user_id}` (`resume.py:169`) → `ResumeService.extract_text` on stored file, saves text; returns `{message, characters}`.
- `POST /resumes/parse/{user_id}` (`resume.py:212`) → `ResumeParserService.parse_resume(force: bool=false)`.
- `GET /resumes/parsed/{user_id}` (`resume.py:230`) → `ResumeRepository.get_parsed_resume`; 404.

**`app/api/jobs.py`** — prefix `/jobs`, repo `JobRepository`, `JobResponse`:
- `GET /jobs/` (`jobs.py:14`) → `get_all`.
- `GET /jobs/latest` (`jobs.py:24`) → `get_latest(limit=10)`.
- `GET /jobs/company/{company}` (`jobs.py:35`) → `get_by_company`.
- `GET /jobs/search` (`jobs.py:46`) → filters `company`,`role`,`batch` → `search`.
- `GET /jobs/{job_id}` (`jobs.py:64`) → `get_by_id`; 404 if None.

**`app/api/ats.py`** — prefix `/ats`, service `ATSMatchingService`, resp `ATSMatchResponse`:
- `POST /ats/match/{user_id}/{job_id}` (`ats.py:14`) → runs match; `ValueError`→404, else→500.
- `GET /ats/{match_id}` (`ats.py:43`) → `get_match`; 404/500.
- `GET /ats/resume/{user_id}` (`ats.py:70`) → `get_all_resume_matches`; `list[ATSMatchResponse]`.
- `GET /ats/job/{job_id}` (`ats.py:96`) → `get_all_job_matches`.
- `DELETE /ats/{match_id}` (`ats.py:123`) → `delete_match`.

**`app/api/calendar.py`** — prefix `/calendar`, service `CalendarSyncService`:
- `POST /calendar/sync/{job_id}` (`calendar.py:13`) → `sync_job`; `ValueError`→404 only (no generic catch).
- `DELETE /calendar/{job_id}` (`calendar.py:31`) → `delete_job_event`; 404 only.

**`app/api/dashboard.py`** — **EMPTY** (single blank line). Defines no router, exports nothing, and is **not imported in `main.py`**. The dashboard API is dead/stub.

**`app/main.py`** extra endpoints (not in a router): `GET /` (SPA), `GET /health` (`main.py:124`), `GET /logs-data` (`main.py:133`), `GET /status` (`main.py:143`), `GET /logs` (`main.py:161`), `POST /graph/{email_id}` (`main.py:181`, `EmailProcessor.process`). Startup (`main.py:51`) runs `create_tables()`, `ServiceContainer.initialize()`, `sync_and_process_emails()`, `start_scheduler()`.

---

### 2. ATS Matching Service (`app/services/ats_matching.py`)

- `match_resume_with_job(db, user_id, job_id)` (`ats_matching.py:14`): loads resume via `ResumeRepository.get_by_user_id` (raises `ValueError` if missing or if `resume.parsed_resume is None`), loads job via `JobRepository.get_by_id` (raises if missing or if neither `skills_required` nor `job_description` present). Builds a `parsed_job` dict of job fields (`ats_matching.py:54-69`), then calls `ServiceContainer.groq().match_resume_job(parsed_resume=resume.parsed_resume, parsed_job=parsed_job)` and persists via `ATSMatchRepository.upsert_match`.
- `get_match` (`:93`), `get_all_resume_matches` (`:109`), `get_all_job_matches` (`:128`), `delete_match` (`:147`).
- `recompute_for_user(db, user_id)` (`:166`): fetches ALL jobs and loops calling `match_resume_with_job` per job, swallowing every exception with `continue` (missing/invalid jobs silently skipped). **Not** in a background task — see Finding #1.
- The actual "algorithm" is **pure LLM**: `GroqService.match_resume_job` (`groq.py:244`) formats the `ATS_MATCH_PROMPT` (`ats_prompt.py:10`) and parses output into `ATSMatchResult` via PydanticOutputParser. Model is `ChatGroq(model="openai/gpt-oss-120b", temperature=0)` (`groq.py:42-46`). No deterministic scoring code — all five sub-scores (`skill/experience/education/keyword/certification`, 0-100 each) plus `overall_score` are LLM-generated, with `matched_skills/missing_skills/strengths/weaknesses/suggestions/analysis` returned.
- `ATSMatchResult` schema (`schemas/ats_match.py:6-75`) — all scores bounded `ge=0 le=100`; `ATSMatchResponse` (`:82`) exposes id, resume_id, job_id, the 6 scores, matched/missing_skills, suggestions, analysis, created_at. `ATSMatchRepository.upsert_match` (`repositories/ats_match.py:55`) upserts on `(resume_id, job_id)`.

---

### 3. Resume Upload / Parsing Flow

- `ResumeService.save_resume(file)` (`resume_service.py:14`): rejects any non-`.pdf` by `Path(file.filename).suffix` (case-insensitive), writes the uploaded stream to `app/uploads/resumes/{uuid4}.pdf` (`UPLOAD_DIR` created at import, `:7-8`). No size limit, no MIME/content validation.
- `ResumeService.extract_text(filepath)` (`resume_service.py:30`): uses **PyMuPDF (`fitz`)** — opens the file, concatenates `page.get_text()` per page, `doc.close()`, returns `.strip()`. (Pure text-layer extraction; no OCR.)
- `ResumeParserService.parse_resume(db, user_id, force=False)` (`resume_parser_service.py:17`): `PARSER_VERSION = "v1"`. Fetches resume; raises 404 if none; raises 400 if `resume_text` missing or `<100` chars; returns cached result early if `resume.parsed_resume and not force` (`:56-66`). Otherwise calls `ServiceContainer.groq().parse_resume(resume.resume_text)` (`groq.py:222`, `RESUME_PARSER_SYSTEM_PROMPT`, Pydantic-parsed into `ParsedResume`), catches any exception → 500, then `ResumeRepository.save_parsed_resume(..., parser_version=ResumeParserService.PARSER_VERSION)` and returns `{message, parser_version, parse_time, resume}`.
- End-to-end upload (`resume.py:85`): save → create/update DB row → extract text → save text → parse (force=True) → recompute ATS vs all jobs.

---

### 4. Playwright Service (`app/services/playwright.py`)

- `PlaywrightService._scrape_async(url)` (`:24`): `async_playwright()`, `p.chromium.launch(headless=True)` (`:28-30`), creates a context with `storage_state=str(STORAGE_STATE)` (`app/auth/storage_state.json`) if the file exists, else a fresh context. `page.goto(url, wait_until="domcontentloaded", timeout=60000)` then `wait_for_timeout(3000)`.
- **Session-expiry detection** (`:54-70`): if the resulting `page.url.lower()` contains `"login"`, `"signin"`, or `"microsoftonline"`, it saves a full-page `debug_login.png` and raises `Exception("RecruitSage session expired. Run login_recruitsage.py again.")`.
- Extracts `page.content()` (writes it to `debug.html` in CWD), `page.title()`, and parses the HTML with BeautifulSoup `html.parser`, returning `{url, title, html, text}` (`text` = stripped, `\n`-separated visible text).
- `scrape(url)` (`:104`) is the sync wrapper — runs `_scrape_async` on a `ThreadPoolExecutor(max_workers=1)` via `asyncio.run`. Module singleton `playwright_service` at `:114`.
- Intended scrape target per docstring/BrowserAuth is the RecruitSage portal (`recruit.thapar.edu`); `temp.py` (`services/temp.py:3`) however scrapes a `docs.langchain.com` URL and prints title/first-500-chars — a debug/test artifact, not part of the running app.

---

### 5. BrowserAuth + Google Calendar Auth

- `BrowserAuth.login()` (`browser_auth.py:13`): `sync_playwright`, `chromium.launch(headless=False)` (headed), navigates to `https://recruit.thapar.edu`, prints "login manually… press ENTER", blocks on `input()`, then saves `context.storage_state(path="app/auth/storage_state.json")`. This produces the storage_state the headless `playwright.py` reuses. Module singleton `browser_auth` at `:44`. (The actual RecruitSage automation that consumes the state lives elsewhere — `recruitsage.py`/`login_recruitsage.py` in repo root, not in the requested scope.)
- `app/auth/google_calendar.py` — `get_calendar_credentials()` (`:26`): single `SCOPES = ["https://www.googleapis.com/auth/calendar"]` (`:7-9`). Reads token from `tokens/calendar_token.json` (absolute path resolved via `BASE_DIR = parents[2]`, i.e. repo root). If token exists but expired+refreshable, refreshes via `Request()`; else runs `InstalledAppFlow.from_client_secrets_file(credentials/credentials2.json, SCOPES).run_local_server(port=0)` (blocks on interactive OAuth browser). Persists refreshed/new token to `tokens/calendar_token.json`. Note `credentials2.json` is the OAuth client file; there is also a `credentials/credentials.json` in the tree (unused by this module).

---

### 6. ServiceContainer (`app/services/service_container.py`)

- Class-level lazily-initialized singletons: `gmail_service: GmailService | None` and `groq_service: GroqService | None` (`:7-8`).
- `initialize()` (`:10`): constructs `GmailService()` and `GroqService()` if `None`. Called at startup (`main.py:60`).
- `gmail()` (`:19`) and `groq()` (`:29`) accessors raise `RuntimeError("ServiceContainer has not been initialized.")` if called before `initialize()`.
- Notably, `GroqService` is **also instantiated at import time** as a module-level singleton `groq_service = GroqService()` in `groq.py:262`; the API/services path uses `ServiceContainer.groq()` instead, so the module-level instance is dead weight (an eager duplicate LLM-client construction on import). The container itself is not a DI framework — just two statics.

---

### 7. Calendar Service & Sync

**`CalendarService`** (`calendar_service.py`): `__init__` builds a `googleapiclient.discovery.build("calendar","v3", credentials=get_calendar_credentials())` and sets `calendar_id="primary"`.
- `create_event(job)` (`:23`): raises `ValueError` if no `application_deadline`; parses the deadline with `dateutil.parser.parse(job.application_deadline.replace("·"," "), fuzzy=True)`, forces start `09:00 Asia/Kolkata` + 1h. Builds an event with summary `📌 Apply: {role} @ {company}`, description carrying company/role/job_type/CTC/stipend/CGPA/batch/apply_url/skills, and popup reminders at 7d/2d/1d/2h. `events().insert(calendarId="primary").execute()`.
- `get_event(event_id)` (`:94`), `update_event(event_id, job)` (`:105`) re-parses the deadline and rewrites summary/location/description/start/end then `.update()`, `delete_event(event_id)` (`:166`) → `.delete()` returns True.

**`CalendarSyncService`** (`calendar_sync_service.py`): statics.
- `sync_job(db, job_id)` (`:9`): `ValueError` if job missing; instantiates `CalendarService()`. If `job.calendar_synced and job.calendar_event_id` → `update_event`, else `create_event` + `JobRepository.mark_calendar_synced(..., event_id=event["id"])`. Returns `{message, event_id, event_link=event["htmlLink"], calendar_synced=True}`.
- `delete_job_event(db, job_id)` (`:48`): `ValueError` if job missing or not synced; `calendar.delete_event` + `JobRepository.clear_calendar_sync`. Returns `{message}`.

---

### Production-Impact Findings (ranked)

1. **`ATSMatchingService.recompute_for_user` runs synchronously, blocking the upload request, on every resume upload** — `resume.py:154` (upload handler) → `ats_matching.py:166-187` loops over **every** job in the DB and issues a synchronous Groq LLM call per job (`groq.py:244`, `ats_prompt.py`). With many jobs this turns `POST /resumes/upload` into a minutes-long blocking request (Groq latency per call), and a failure in any single job aborts the remaining recompute (the `continue` only swallows *per-iteration* errors; there is no background task, no pagination, no rate limiting). This is the top demonstrated issue: a single upload triggers N expensive synchronous LLM calls.
2. **Upload endpoint lacks a fallback catch around `ResumeService.extract_text` / parsing of corrupt PDFs** — `resume.py:94-96` only catches `ValueError` from `save_resume`. `fitz.open`/`page.get_text()` on a non-PDF named `.pdf` (or truncated file) raises an uncaught exception → raw 500, and the DB row was already created/updated before extraction, leaving a half-populated resume. `save_resume` also does no content/MIME/size validation (accepts any bytes with a `.pdf` extension) — an unvalidated-upload/robustness gap.
3. **`app/api/dashboard.py` is completely empty** — no router, not registered in `main.py`. Any frontend expectation of a dashboard API 404s. (Stub/dead code, not a runtime crash by itself.)
4. **Unbalanced error handling in `ats.py`/`calendar.py`** — `ats.py` catches generic `Exception`→500 (good) but `calendar.py:13,31` catches only `ValueError`→404, so any Google API or `parser.parse` failure (e.g. an unparseable `application_deadline` → `ValueError`/`ParserError`) surfaces as an unhandled 500 with no friendly message. `calendar_service.create_event` (`:34`) also calls `.replace(hour=9,...)` on the parsed deadline — if the deadline string lacks a time component, `dateutil` defaults work, but a truly garbage deadline propagates.
5. **Eager duplicate `GroqService` instance at import** — `groq.py:262` (`groq_service = GroqService()`, builds a `ChatGroq` client) is never used by the API path (services call `ServiceContainer.groq()`); it constructs an LLM client on every module import for nothing. Plus `groq.py` has repeated duplicate imports (`PydanticOutputParser`, `ChatPromptTemplate`, `ChatGroq`, `load_dotenv` at lines 5,14,15,28,30) and `ats_matching.py` imports `JobRepository` twice (`:4` and `:9`) — technical debt, no functional break.

### Recommendation
Move `recompute_for_user` into a background task (e.g. `BackgroundTasks`/`asyncio`/celery) so `POST /resumes/upload` returns promptly; wrap the upload flow's `extract_text`+parse in a try/except that rolls back or 400s cleanly; add upload size/MIME checks; either implement or remove the empty `dashboard.py` router; and add generic exception handlers in `calendar.py` and `calendar_service` for parse/API failures.

### Not covered / Uncertain
- Did not read `GmailService` (`services/gmail.py`), `EmailProcessor`/`email_processor.py`, `recruitsage.py`, `parser_service.py`, or `services/calendar.py` — outside the requested scope but used by startup (`main.py:62`) and the `/graph` endpoint.
- Did not verify the `ATSMatch`/`Resume`/`Job` ORM model defaults (e.g. that `ATSMatch.created_at` is DB-defaulted for the `ATSMatchResponse` model), nor `JobRepository`/`ResumeRepository` internals — inferred their signatures from call sites. If `created_at` lacks a default, new `upsert_match` rows would violate `ATSMatchResponse.created_at` (non-optional). `ResumeRepository.get_parsed_resume` return shape also inferred.
- `browser_auth.py` produces the RecruitSage storage_state, but the actual login/scrape automation that consumes it (`recruitsage.py`, root `login_recruitsage.py`) was not read, so the full "what it scrapes" is only partially evidenced (playwright.py itself is a generic HTML/text fetcher; the RecruitSage field-extraction logic lives in the Groq `parse_job`/`JOB_PARSER_SYSTEM_PROMPT` path, not shown here).

## Compressed Report (what the parent actually received)

<HYDRATION_REPORT>
I'll read all the required files in parallel batches.The dashboard.py file is empty. Let me read the GroqService (the actual LLM used for ATS matching and resume parsing) and relevant schemas to fully describe the algorithms and return types.Let me check the ATS prompt and how the app initializes services and routers.I have comprehensive coverage of all requested files plus the supporting Groq service, ATS prompt/schema, repository, and main.py. Here is the full report.

## Exploration Report

**Confidence**: HIGH — read every named file in full plus the Groq LLM service, ATS prompt/schema, ATSMatch repository, and `main.py` (router registration + startup init).

**Files Examined**: `app/api/{ats,calendar,dashboard,jobs,resume,users}.py`, `app/services/{ats_matching,resume_service,resume_parser_service,playwright,browser_auth,service_container,temp,calendar_service,calendar_sync_service,groq}.py`, `app/auth/google_calendar.py`, `app/schemas/ats_match.py`, `app/schemas/resume.py`, `app/prompts/ats_prompt.py`, `app/repositories/ats_match.py`, `app/main.py`.

**Key Tool Path**: listDirectory → readFiles → groq/schema/prompt/main reads.

---

### 1. API Endpoints (all routers registered in `main.py:45-49`; no auth/security middleware on any route)

**`app/api/users.py`** — prefix `/users`, repo `UserRepository`:
- `POST /users` (`users.py:18`) → body `UserCreate`, resp `UserResponse`; 409 if email exists; creates user via `UserRepository.create`.
- `GET /users` (`users.py:36`) → resp `list[UserResponse]`; `get_all`.
- `GET /users/{user_id}` (`users.py:47`) → `get`; 404 if missing.
- `PUT /users/{user_id}` (`users.py:67`) → body `UserUpdate`, resp `UserResponse`; `update`; 404 if missing.

**`app/api/resume.py`** — prefix `/resumes`, repo `ResumeRepository` + services:
- `GET /resumes/` (`resume.py:23`) → `list[ResumeResponse]`; `get_all`.
- `GET /resumes/{resume_id}` (`resume.py:35`) → `ResumeResponse`; `get_by_id`; 404.
- `DELETE /resumes/{resume_id}` (`resume.py:59`) → `delete`; 404.
- `POST /resumes/upload/{user_id}` (`resume.py:85`) → multipart `file: UploadFile`, `ResumeService.save_resume` then create-or-update record, `ResumeService.extract_text`, `update_resume_text`, `ResumeParserService.parse_resume(force=True)`, then `ATSMatchingService.recompute_for_user` (see Finding #1). Only `save_resume`'s `ValueError` is caught (→400); downstream `extract_text`/parse errors are not fully handled (see #2).
- `POST /resumes/extract/{user_id}` (`resume.py:169`) → `ResumeService.extract_text` on stored file, saves text; returns `{message, characters}`.
- `POST /resumes/parse/{user_id}` (`resume.py:212`) → `ResumeParserService.parse_resume(force: bool=false)`.
- `GET /resumes/parsed/{user_id}` (`resume.py:230`) → `ResumeRepository.get_parsed_resume`; 404.

**`app/api/jobs.py`** — prefix `/jobs`, repo `JobRepository`, `JobResponse`:
- `GET /jobs/` (`jobs.py:14`) → `get_all`.
- `GET /jobs/latest` (`jobs.py:24`) → `get_latest(limit=10)`.
- `GET /jobs/company/{company}` (`jobs.py:35`) → `get_by_company`.
- `GET /jobs/search` (`jobs.py:46`) → filters `company`,`role`,`batch` → `search`.
- `GET /jobs/{job_id}` (`jobs.py:64`) → `get_by_id`; 404 if None.

**`app/api/ats.py`** — prefix `/ats`, service `ATSMatchingService`, resp `ATSMatchResponse`:
- `POST /ats/match/{user_id}/{job_id}` (`ats.py:14`) → runs match; `ValueError`→404, else→500.
- `GET /ats/{match_id}` (`ats.py:43`) → `get_match`; 404/500.
- `GET /ats/resume/{user_id}` (`ats.py:70`) → `get_all_resume_matches`; `list[ATSMatchResponse]`.
- `GET /ats/job/{job_id}` (`ats.py:96`) → `get_all_job_matches`.
- `DELETE /ats/{match_id}` (`ats.py:123`) → `delete_match`.

**`app/api/calendar.py`** — prefix `/calendar`, service `CalendarSyncService`:
- `POST /calendar/sync/{job_id}` (`calendar.py:13`) → `sync_job`; `ValueError`→404 only (no generic catch).
- `DELETE /calendar/{job_id}` (`calendar.py:31`) → `delete_job_event`; 404 only.

**`app/api/dashboard.py`** — **EMPTY** (single blank line). Defines no router, exports nothing, and is **not imported in `main.py`**. The dashboard API is dead/stub.

**`app/main.py`** extra endpoints (not in a router): `GET /` (SPA), `GET /health` (`main.py:124`), `GET /logs-data` (`main.py:133`), `GET /status` (`main.py:143`), `GET /logs` (`main.py:161`), `POST /graph/{email_id}` (`main.py:181`, `EmailProcessor.process`). Startup (`main.py:51`) runs `create_tables()`, `ServiceContainer.initialize()`, `sync_and_process_emails()`, `start_scheduler()`.

---

### 2. ATS Matching Service (`app/services/ats_matching.py`)

- `match_resume_with_job(db, user_id, job_id)` (`ats_matching.py:14`): loads resume via `ResumeRepository.get_by_user_id` (raises `ValueError` if missing or if `resume.parsed_resume is None`), loads job via `JobRepository.get_by_id` (raises if missing or if neither `skills_required` nor `job_description` present). Builds a `parsed_job` dict of job fields (`ats_matching.py:54-69`), then calls `ServiceContainer.groq().match_resume_job(parsed_resume=resume.parsed_resume, parsed_job=parsed_job)` and persists via `ATSMatchRepository.upsert_match`.
- `get_match` (`:93`), `get_all_resume_matches` (`:109`), `get_all_job_matches` (`:128`), `delete_match` (`:147`).
- `recompute_for_user(db, user_id)` (`:166`): fetches ALL jobs and loops calling `match_resume_with_job` per job, swallowing every exception with `continue` (missing/invalid jobs silently skipped). **Not** in a background task — see Finding #1.
- The actual "algorithm" is **pure LLM**: `GroqService.match_resume_job` (`groq.py:244`) formats the `ATS_MATCH_PROMPT` (`ats_prompt.py:10`) and parses output into `ATSMatchResult` via PydanticOutputParser. Model is `ChatGroq(model="openai/gpt-oss-120b", temperature=0)` (`groq.py:42-46`). No deterministic scoring code — all five sub-scores (`skill/experience/education/keyword/certification`, 0-100 each) plus `overall_score` are LLM-generated, with `matched_skills/missing_skills/strengths/weaknesses/suggestions/analysis` returned.
- `ATSMatchResult` schema (`schemas/ats_match.py:6-75`) — all scores bounded `ge=0 le=100`; `ATSMatchResponse` (`:82`) exposes id, resume_id, job_id, the 6 scores, matched/missing_skills, suggestions, analysis, created_at. `ATSMatchRepository.upsert_match` (`repositories/ats_match.py:55`) upserts on `(resume_id, job_id)`.

---

### 3. Resume Upload / Parsing Flow

- `ResumeService.save_resume(file)` (`resume_service.py:14`): rejects any non-`.pdf` by `Path(file.filename).suffix` (case-insensitive), writes the uploaded stream to `app/uploads/resumes/{uuid4}.pdf` (`UPLOAD_DIR` created at import, `:7-8`). No size limit, no MIME/content validation.
- `ResumeService.extract_text(filepath)` (`resume_service.py:30`): uses **PyMuPDF (`fitz`)** — opens the file, concatenates `page.get_text()` per page, `doc.close()`, returns `.strip()`. (Pure text-layer extraction; no OCR.)
- `ResumeParserService.parse_resume(db, user_id, force=False)` (`resume_parser_service.py:17`): `PARSER_VERSION = "v1"`. Fetches resume; raises 404 if none; raises 400 if `resume_text` missing or `<100` chars; returns cached result early if `resume.parsed_resume and not force` (`:56-66`). Otherwise calls `ServiceContainer.groq().parse_resume(resume.resume_text)` (`groq.py:222`, `RESUME_PARSER_SYSTEM_PROMPT`, Pydantic-parsed into `ParsedResume`), catches any exception → 500, then `ResumeRepository.save_parsed_resume(..., parser_version=ResumeParserService.PARSER_VERSION)` and returns `{message, parser_version, parse_time, resume}`.
- End-to-end upload (`resume.py:85`): save → create/update DB row → extract text → save text → parse (force=True) → recompute ATS vs all jobs.

---

### 4. Playwright Service (`app/services/playwright.py`)

- `PlaywrightService._scrape_async(url)` (`:24`): `async_playwright()`, `p.chromium.launch(headless=True)` (`:28-30`), creates a context with `storage_state=str(STORAGE_STATE)` (`app/auth/storage_state.json`) if the file exists, else a fresh context. `page.goto(url, wait_until="domcontentloaded", timeout=60000)` then `wait_for_timeout(3000)`.
- **Session-expiry detection** (`:54-70`): if the resulting `page.url.lower()` contains `"login"`, `"signin"`, or `"microsoftonline"`, it saves a full-page `debug_login.png` and raises `Exception("RecruitSage session expired. Run login_recruitsage.py again.")`.
- Extracts `page.content()` (writes it to `debug.html` in CWD), `page.title()`, and parses the HTML with BeautifulSoup `html.parser`, returning `{url, title, html, text}` (`text` = stripped, `\n`-separated visible text).
- `scrape(url)` (`:104`) is the sync wrapper — runs `_scrape_async` on a `ThreadPoolExecutor(max_workers=1)` via `asyncio.run`. Module singleton `playwright_service` at `:114`.
- Intended scrape target per docstring/BrowserAuth is the RecruitSage portal (`recruit.thapar.edu`); `temp.py` (`services/temp.py:3`) however scrapes a `docs.langchain.com` URL and prints title/first-500-chars — a debug/test artifact, not part of the running app.

---

### 5. BrowserAuth + Google Calendar Auth

- `BrowserAuth.login()` (`browser_auth.py:13`): `sync_playwright`, `chromium.launch(headless=False)` (headed), navigates to `https://recruit.thapar.edu`, prints "login manually… press ENTER", blocks on `input()`, then saves `context.storage_state(path="app/auth/storage_state.json")`. This produces the storage_state the headless `playwright.py` reuses. Module singleton `browser_auth` at `:44`. (The actual RecruitSage automation that consumes the state lives elsewhere — `recruitsage.py`/`login_recruitsage.py` in repo root, not in the requested scope.)
- `app/auth/google_calendar.py` — `get_calendar_credentials()` (`:26`): single `SCOPES = ["https://www.googleapis.com/auth/calendar"]` (`:7-9`). Reads token from `tokens/calendar_token.json` (absolute path resolved via `BASE_DIR = parents[2]`, i.e. repo root). If token exists but expired+refreshable, refreshes via `Request()`; else runs `InstalledAppFlow.from_client_secrets_file(credentials/credentials2.json, SCOPES).run_local_server(port=0)` (blocks on interactive OAuth browser). Persists refreshed/new token to `tokens/calendar_token.json`. Note `credentials2.json` is the OAuth client file; there is also a `credentials/credentials.json` in the tree (unused by this module).

---

### 6. ServiceContainer (`app/services/service_container.py`)

- Class-level lazily-initialized singletons: `gmail_service: GmailService | None` and `groq_service: GroqService | None` (`:7-8`).
- `initialize()` (`:10`): constructs `GmailService()` and `GroqService()` if `None`. Called at startup (`main.py:60`).
- `gmail()` (`:19`) and `groq()` (`:29`) accessors raise `RuntimeError("ServiceContainer has not been initialized.")` if called before `initialize()`.
- Notably, `GroqService` is **also instantiated at import time** as a module-level singleton `groq_service = GroqService()` in `groq.py:262`; the API/services path uses `ServiceContainer.groq()` instead, so the module-level instance is dead weight (an eager duplicate LLM-client construction on import). The container itself is not a DI framework — just two statics.

---

### 7. Calendar Service & Sync

**`CalendarService`** (`calendar_service.py`): `__init__` builds a `googleapiclient.discovery.build("calendar","v3", credentials=get_calendar_credentials())` and sets `calendar_id="primary"`.
- `create_event(job)` (`:23`): raises `ValueError` if no `application_deadline`; parses the deadline with `dateutil.parser.parse(job.application_deadline.replace("·"," "), fuzzy=True)`, forces start `09:00 Asia/Kolkata` + 1h. Builds an event with summary `📌 Apply: {role} @ {company}`, description carrying company/role/job_type/CTC/stipend/CGPA/batch/apply_url/skills, and popup reminders at 7d/2d/1d/2h. `events().insert(calendarId="primary").execute()`.
- `get_event(event_id)` (`:94`), `update_event(event_id, job)` (`:105`) re-parses the deadline and rewrites summary/location/description/start/end then `.update()`, `delete_event(event_id)` (`:166`) → `.delete()` returns True.

**`CalendarSyncService`** (`calendar_sync_service.py`): statics.
- `sync_job(db, job_id)` (`:9`): `ValueError` if job missing; instantiates `CalendarService()`. If `job.calendar_synced and job.calendar_event_id` → `update_event`, else `create_event` + `JobRepository.mark_calendar_synced(..., event_id=event["id"])`. Returns `{message, event_id, event_link=event["htmlLink"], calendar_synced=True}`.
- `delete_job_event(db, job_id)` (`:48`): `ValueError` if job missing or not synced; `calendar.delete_event` + `JobRepository.clear_calendar_sync`. Returns `{message}`.

---

### Production-Impact Findings (ranked)

1. **`ATSMatchingService.recompute_for_user` runs synchronously, blocking the upload request, on every resume upload** — `resume.py:154` (upload handler) → `ats_matching.py:166-187` loops over **every** job in the DB and issues a synchronous Groq LLM call per job (`groq.py:244`, `ats_prompt.py`). With many jobs this turns `POST /resumes/upload` into a minutes-long blocking request (Groq latency per call), and a failure in any single job aborts the remaining recompute (the `continue` only swallows *per-iteration* errors; there is no background task, no pagination, no rate limiting). This is the top demonstrated issue: a single upload triggers N expensive synchronous LLM calls.
2. **Upload endpoint lacks a fallback catch around `ResumeService.extract_text` / parsing of corrupt PDFs** — `resume.py:94-96` only catches `ValueError` from `save_resume`. `fitz.open`/`page.get_text()` on a non-PDF named `.pdf` (or truncated file) raises an uncaught exception → raw 500, and the DB row was already created/updated before extraction, leaving a half-populated resume. `save_resume` also does no content/MIME/size validation (accepts any bytes with a `.pdf` extension) — an unvalidated-upload/robustness gap.
3. **`app/api/dashboard.py` is completely empty** — no router, not registered in `main.py`. Any frontend expectation of a dashboard API 404s. (Stub/dead code, not a runtime crash by itself.)
4. **Unbalanced error handling in `ats.py`/`calendar.py`** — `ats.py` catches generic `Exception`→500 (good) but `calendar.py:13,31` catches only `ValueError`→404, so any Google API or `parser.parse` failure (e.g. an unparseable `application_deadline` → `ValueError`/`ParserError`) surfaces as an unhandled 500 with no friendly message. `calendar_service.create_event` (`:34`) also calls `.replace(hour=9,...)` on the parsed deadline — if the deadline string lacks a time component, `dateutil` defaults work, but a truly garbage deadline propagates.
5. **Eager duplicate `GroqService` instance at import** — `groq.py:262` (`groq_service = GroqService()`, builds a `ChatGroq` client) is never used by the API path (services call `ServiceContainer.groq()`); it constructs an LLM client on every module import for nothing. Plus `groq.py` has repeated duplicate imports (`PydanticOutputParser`, `ChatPromptTemplate`, `ChatGroq`, `load_dotenv` at lines 5,14,15,28,30) and `ats_matching.py` imports `JobRepository` twice (`:4` and `:9`) — technical debt, no functional break.

### Recommendation
Move `recompute_for_user` into a background task (e.g. `BackgroundTasks`/`asyncio`/celery) so `POST /resumes/upload` returns promptly; wrap the upload flow's `extract_text`+parse in a try/except that rolls back or 400s cleanly; add upload size/MIME checks; either implement or remove the empty `dashboard.py` router; and add generic exception handlers in `calendar.py` and `calendar_service` for parse/API failures.

### Not covered / Uncertain
- Did not read `GmailService` (`services/gmail.py`), `EmailProcessor`/`email_processor.py`, `recruitsage.py`, `parser_service.py`, or `services/calendar.py` — outside the requested scope but used by startup (`main.py:62`) and the `/graph` endpoint.
- Did not verify the `ATSMatch`/`Resume`/`Job` ORM model defaults (e.g. that `ATSMatch.created_at` is DB-defaulted for the `ATSMatchResponse` model), nor `JobRepository`/`ResumeRepository` internals — inferred their signatures from call sites. If `created_at` lacks a default, new `upsert_match` rows would violate `ATSMatchResponse.created_at` (non-optional). `ResumeRepository.get_parsed_resume` return shape also inferred.
- `browser_auth.py` produces the RecruitSage storage_state, but the actual login/scrape automation that consumes it (`recruitsage.py`, root `login_recruitsage.py`) was not read, so the full "what it scrapes" is only partially evidenced (playwright.py itself is a generic HTML/text fetcher; the RecruitSage field-extraction logic lives in the Groq `parse_job`/`JOB_PARSER_SYSTEM_PROMPT` path, not shown here).

---
[Exploration: Explore (deepseek-v4-flash) | 62236ms | 5 turns | 12 tools | 31359in/7673out tokens | status: completed]
</HYDRATION_REPORT>

CRITICAL: Write your final answer DIRECTLY from the findings above. Do NOT re-page files the sub-agent already covered (no whole-file skeleton/symbols/read on those paths). To confirm one specific cited line, a narrow sb_read_code range (<=40 lines) is allowed. Files the report did NOT cover stay fully readable — locate them with superbrain_listDirectory / superbrain_search instead of guessing.

---
**Explore coverage (harness):** opened 1 file(s) over 5 turn(s). listed but not opened: ., app/api, app/services, app/auth. Treat any subsystem this report does not explicitly cover as UNVERIFIED, not absent - confirm with a direct read or say what you could not verify.
