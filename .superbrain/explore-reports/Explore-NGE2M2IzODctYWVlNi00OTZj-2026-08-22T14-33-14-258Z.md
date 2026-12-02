# Sub-Agent Report Trace

- **Agent**: Explore
- **Session**: /NGE2M2IzODctYWVlNi00OTZjLTkwMmYtYzc4MzY5ZTRhZjA4
- **Raw report chars**: 16689
- **Compressed (delivered to parent) chars**: 17252
- **Distinct files mentioned in raw report**: 32

## Spawn Prompt (what the parent asked)

Explore the GRAPH PIPELINE and AI/PROMPT subsystem of this FastAPI Python project at e:\resuai. Read ALL files in app/graph/ (builder.py, constants.py, node_utils.py, router.py, state.py, nodes/*.py — load_email, classify_email, extract_link, validate_url, playwright_scraper, parse_job, ats_match, save_job, calendar_sync, finish), app/prompts/ (ats_prompt.py, email_classifier.py, job_parser.py, resume_parser_prompt.py and .txt prompt files), app/services/email_processor.py, app/services/groq.py, and app/services/parser_service.py.

Report a thorough summary covering:
1. The overall graph architecture: what state object flows through it, what library (langgraph?) wires it together, node execution order/flow (read router.py and builder.py carefully).
2. Every node: its purpose, inputs/outputs, what it does in detail (including what LLM calls via groq, what external calls via playwright/gmail).
3. The prompts used: what each prompt instructs the model to do, what schema the output is parsed into.
4. How the EmailProcessor.process(email_id) orchestrates a run (entry point).
5. The Groq service: model names, how it calls the LLM, any JSON parsing logic.

Quote key signatures (file_path:line_number). Be comprehensive.

## Raw Report (what the sub-agent produced, pre-compression)

I'll explore the graph pipeline and AI/prompt subsystem systematically. Let me start by enumerating the scope.Let me read the core graph wiring files first.Now let me read all the nodes in parallel.Now let me read the prompts and the key services.Now let me read the key services: email_processor.py, groq.py, and parser_service.py.Let me read the schemas and the supporting services to complete the picture.Let me check the repositories to verify DB commit behavior, which affects whether saves persist.I have thoroughly read all in-scope files plus the schemas, repositories, and supporting services. Here is the comprehensive report.

## Exploration Report

**Confidence**: HIGH — every in-scope file read whole, plus schemas, repos, and the four downstream services (playwright, ats_matching, calendar_sync_service, service_container) needed to trace DB writes and LLM calls.

**Files Examined**: `app/graph/{state,builder,router,constants,node_utils}.py`, `app/graph/nodes/{load_email,classify_email,extract_link,validate_url,playwright_scraper,parse_job,save_job,ats_match,calendar_sync,finish}.py`, `app/prompts/{email_classifier,job_parser,ats_prompt,resume_parser_prompt}.py` + `.txt` files, `app/services/{email_processor,groq,parser_service,playwright,service_container,ats_matching,calendar_sync_service}.py`, `app/schemas/{email_classification,job,ats_match}.py`, `app/repositories/{job,email,ats_match}.py`.

### 1. Graph architecture & wiring
- **Library**: `langgraph`. `builder.py:20` creates `StateGraph(WorkflowState)`, registers 10 nodes (`:26-52`), and `:105` compiles into `placement_graph` (module-level singleton).
- **State object**: `WorkflowState` is a `TypedDict` (`state.py:6-31`) — keys `email_id`, `email`, `classification`, `recruitsage_url`, `url_valid`, `page_html`, `page_text`, `page_title`, `job`, `job_id`, `status`, `errors`, `calendar_event_id`. All nodes mutate this same dict in place (each returns `state`). `status` is the handshake string driving conditional routing.
- **Flow** (builder.py + router.py):
  1. `START → load_email` (`:57`)
  2. `load_email → classify_email` (`:59`)
  3. `classify_email` → **placement_router** (`:61-64`): `classification is None` or `not is_placement` → `finish`; else → `extract_link` (`router.py:4-14`)
  4. `extract_link → validate_url` (`:66-69`)
  5. `validate_url` → **url_router** (`:71-74`): `url_valid` → `playwright_scraper`, else `finish` (`router.py:17-22`)
  6. `playwright_scraper` → **scrape_router** (`:76-79`): `status=="PAGE_SCRAPED"` → `parse_job`, else `finish` (`router.py:25-30`)
  7. `parse_job` → **parse_router** (`:81-84`): `status=="JOB_PARSED"` → `save_job`, else `finish` (`router.py:33-38`)
  8. `save_job` → **save_router** (`:86-89`): `status in {"JOB_SAVED","JOB_ALREADY_EXISTS"}` → `ats_match`, else `finish` (`router.py:41-49`)
  9. `ats_match` → **ats_router** (`:91-94`): `status=="ATS_MATCHED"` → `calendar_sync`, else `finish` (`router.py:52-57`)
  10. `calendar_sync → finish → END` (`:96-103`)
  - `constants.py` is empty (dead file). Any node not on a happy path short-circuits to `finish`, which is the single terminal that persists the final `status`.

### 2. Nodes
- **load_email** (`load_email.py:5-47`): opens a `SessionLocal`, loads `Email` by `email_id`, and if found copies `id, gmail_message_id, subject, sender, body, links, processed, received_time` into `state["email"]` (`:23-41`). If not found, appends "Email not found" to errors and returns (does NOT set a status). No LLM/external calls.
- **classify_email** (`classify_email.py:15-99`): re-queries the Email, then calls `ServiceContainer.groq().classify_email(subject, sender, body)` (`:50-54`) → sets `state["classification"]`, `state["recruitsage_url"]`, `status="EMAIL_CLASSIFIED"`, and persists `email.processing_stage="EMAIL_CLASSIFIED"` + commit (`:62-64`). On exception: rollback, `status="FAILED"`, sets email stage FAILED. Note it imports but never uses `update_email_stage` (`:7`). Uses Groq LLM; no external calls.
- **extract_link** (`extract_link.py:4-23`): takes `classification.recruitsage_url`; if falsy, scans `state["email"]["links"]` for any containing `"recruit.thapar.edu"`, taking the first with `.rstrip(".")` (`:15-16`). Sets `status="LINK_EXTRACTED"`. Pure in-memory.
- **validate_url** (`validate_url.py:15-111`): `SUPPORTED_DOMAINS={"recruit.thapar.edu"}` (`:8-10`). If no URL → `SKIPPED_NO_RECRUITSAGE_URL`. Parses with `urlparse`, rejects non-http(s) scheme and unsupported domain (`domain.endswith(d)` check `:59-62`); on success sets `url_valid=True`, `status="URL_VALID"`. Every branch calls `update_email_stage` (a `node_utils.py:10-26` helper that opens its own DB session, calls `EmailRepository.update_processing_stage`, logs, closes). No LLM.
- **playwright_scraper** (`playwright_scraper.py:11-73`): calls `playwright_service.scrape(url)` (`:36`) → stores `page_html`, `page_text`, `page_title`, `status="PAGE_SCRAPED"`. The Playwright service (`playwright.py:104-111`) runs async scrape in a thread; `_scrape_async` (`:24-102`) launches headless Chromium, loads persisted `app/auth/storage_state.json` for the authenticated RecruitSage session, navigates (`wait_until="domcontentloaded"`, 60s, 3s settle), detects expired login by checking URL for `login/signin/microsoftonline` (`:56-70`, raises "session expired"), extracts text via BeautifulSoup. External call: Playwright browser.
- **parse_job** (`parse_job.py:11-73`): if no `page_text` → `JOB_PARSE_FAILED`. Calls `ServiceContainer.groq().parse_job(page_text)` (`:40`), stores `state["job"] = job.model_dump()` (`:42`), `status="JOB_PARSED"`. Groq LLM call.
- **save_job** (`save_job.py:12-151`): checks existing job by email via `JobRepository.get_by_email` (`:55-58`). If exists and `_is_blank_job(existing)` (all 13 fields empty, `:12-31`) → `JobRepository.update` and `JOB_SAVED`. If exists non-blank → `JOB_ALREADY_EXISTS` (reuses `existing.id`). Else `JobRepository.create(db, job_data=state["job"], email_id=...)` (`:104-108`) → `JOB_SAVED`. All three branches set `state["job_id"]`. DB writes via repo (each commits internally — verified in job_repository.py `create`/`update`). Note: the two non-creation branches call `EmailRepository.update_processing_stage` directly; the create path does too (`:112-116`). No LLM.
- **ats_match** (`ats_match.py:15-87`): guards `job_id` missing → `ATS_MATCH_FAILED`. Loads ALL users (`UserRepository.get_all`, `:30`), and for each user with a `parsed_resume` calls `ATSMatchingService.match_resume_with_job` (`:42-46`) which itself calls `groq().match_resume_job` (an LLM call per user) and upserts the result (`ats_matching.py:75-89`, repo `upsert_match` commits). Per-user exceptions are swallowed and loop continues (`:49-55`). Sets `status="ATS_MATCHED"` even when `matched_users==0` (`:57`). LLM call per matched user.
- **calendar_sync** (`calendar_sync.py:13-77`): guards `job_id` → `CALENDAR_SYNC_FAILED`. Calls `CalendarSyncService.sync_job` (`:38-41`), stores `state["calendar_event_id"]`, `status="CALENDAR_SYNCED"`. The service (`calendar_sync_service.py:9-46`) creates or updates a Google Calendar event via `CalendarService` and marks the job synced. External call: Google Calendar API.
- **finish** (`finish.py:10-33`): if no status → `FINISHED`; if `status=="EMAIL_CLASSIFIED"` with non-placement classification → `SKIPPED_NON_PLACEMENT` (`:15-20`); otherwise preserves current status. Persists final status via `update_email_stage`, logs errors, returns. Terminal node → END.

### 3. Prompts & output schemas
- **email_classifier** (`prompts/email_classifier.py:1-112`): instructs a "campus placement email classifier" to decide placement-relatedness, extract company/role/RecruitSage URL/deadline, give 0-1 confidence and a reason; lists placement/non-placement examples and demands bare JSON matching the schema. Parsed into **`EmailClassification`** (`schemas/email_classification.py:5-46`: `is_placement`(required bool), `confidence`(0-1), `company`/`role`/`recruitsage_url`/`deadline`(optional str), `reason`(required str)). The prompt is appended with `{format_instructions}` (PydanticOutputParser instructions) in `groq.py:184-185`.
- **job_parser** (`prompts/job_parser.py:1-36`): instructs extraction of 14 fields exactly (company, role, job_type, location, ctc, stipend, minimum_cgpa, batch, application_deadline, eligible_branches, selection_process, skills_required, job_description, apply_url), null for missing, JSON arrays for lists, "Return ONLY valid JSON" + `{format_instructions}`. Parsed into **`Job`** (`schemas/job.py:6-33`).
- **ats_prompt** (`prompts/ats_prompt.py:10-72`): instructs comparing resume vs job, scoring 5 criteria 0-100 + overall, then `matched_skills`/`missing_skills`/`strengths`/`weaknesses`/`suggestions`/`analysis`, "Output ONLY valid JSON", uses `ats_match_parser` (PydanticOutputParser over **`ATSMatchResult`**, `schemas/ats_match.py:6-75`).
- **resume_parser_prompt** (`prompts/resume_parser_prompt.py:4-31`): ATS resume parser, rules against hallucination, empty string/list for missing, parse into `ParsedResume` (used by `groq.parse_resume`, outside graph pipeline).
- **Stale/unused prompt files**: `email_classifier.txt` (111 lines, duplicates the .py content but is NOT imported anywhere), `classifier_prompt.txt` (empty file), `parser_prompt.txt` (63 lines — an older field list incl. interview/test dates, duration, backlogs that do NOT match the `Job` schema; also unused). Code only uses the `.py` modules. Dead artifacts.
- **Output-parsing gap**: the classifier prompt demands bare JSON with no code fences, but `groq.classify_email` (`groq.py:214-220`) has NO recovery if the model returns fenced/extra-wrapped JSON — it just raises `ValueError`. By contrast `parse_job` (`groq.py:112-152`) has a robust `_extract_json` fallback stripping ```json fences / first {…} or […]. This asymmetry matters (see Findings).

### 4. EmailProcessor.process (entry point)
`email_processor.py:37-89`. There is an OLD commented-out `EmailProcessor` at the top (`:1-24`) that the re-implementation replaces. The live `process(email_id)`:
1. Opens a DB session, calls `EmailRepository.mark_processing(db, email_id)` → sets stage `"EMAIL_PROCESSING"` (`:46`), closes session.
2. Builds `initial_state` (all `None`/`False`/`[]`, `status="GRAPH_STARTED"`) — note it does **not** initialize the `calendar_event_id` key that `WorkflowState` declares.
3. `result = placement_graph.invoke(initial_state)` (`:80`) — synchronous langgraph run.
4. Logs and returns the final state dict.
`ServiceContainer` (`service_container.py:5-37`) lazily holds singletons; `groq()` raises `RuntimeError` if `initialize()` was never called. Note `classify_email_node`, `parse_job_node`, and `ats_matching` all call `ServiceContainer.groq()` directly, so `initialize()` must have run before `process`.

### 5. Groq service (`groq.py`)
- **Model**: `ChatGroq(api_key=os.getenv("GROQ_API_KEY"), model="openai/gpt-oss-120b", temperature=0)` (`:42-46`). Single model for all four LLM tasks.
- **Methods**: `parse_job(page_text)` (`:84-168`) — shrinks text to 12000 chars, builds a ChatPromptTemplate (system job prompt + format_instructions; human "Page text"), `prompt | llm`, invokes, parses with `self.job_parser` (PydanticOutputParser over `Job`), with the `_extract_json` fenced/raw recovery fallback, then a non-empty sanity check (`:154-166`) raising `ValueError("Parsed job is empty.")` if none of a short field list is present. `classify_email(subject, sender, body)` (`:169-220`) — shrinks body to 6000 chars, same chain pattern, parses with `self.parser` (over `EmailClassification`), no recovery fallback. `parse_resume(resume_text)` (`:222-242`) and `match_resume_job(parsed_resume, parsed_job)` (`:244-261`) — plain `llm.invoke(prompt.format(...))` with Pydantic parsing; note `match_resume_job` passes the resume/job dicts straight into `.format()` with **no `_shrink_text` truncation**. Helpers: `_normalize_text` collapses 3+ newlines; `_shrink_text` keeps head 80% + tail 20% around a `[TRUNCATED FOR MODEL LIMIT]` marker (`:54-82`). There are duplicate imports (`PydanticOutputParser` 3×, `ChatPromptTemplate` 2×) — cosmetic.

### Findings (ranked by demonstrable production impact)

1. **`_shrink_text` head+tail truncation can silently drop the exact data the LLM must extract → incomplete jobs or skipped emails.** `groq.py:72-82` keeps only the first 80% and last 20% of the body/page. In `parse_job` (`MAX_PAGE_TEXT_CHARS=12000`, `:85-88`) and `classify_email` (`MAX_EMAIL_BODY_CHARS=6000`, `:175-178`), any company/role/CTC/deadline/RecruitSage-URL that sits in the middle of a long placement page or email is physically removed before the model sees it. The parser then either produces partial data that passes the `parse_job` non-empty check and is **saved as a correct-looking but incomplete Job** (`:154-166` only guards against *all* of a short field subset being empty), or the classifier returns `recruitsage_url=null`/`is_placement=false` and the whole email is routed to `finish` and skipped. This is the clearest path to an incorrect outcome: no error surfaces, the truncation marker is invisible to any consumer.

2. **`classify_email` has no JSON-extraction recovery while `parse_job` does → a single fenced/verbose classification output fails the entire email.** `groq.py:214-220` wraps the bare parse in a try/except that immediately raises `ValueError`; there is no `_extract_json` fallback equivalent to `:120-152`. `parse_job` was hardened for exactly this failure mode, so the same model is known to emit non-bare JSON — making it likely the classifier will too, turning a recoverable formatting issue into `status="FAILED"` (classify_email_node `:74-95`) and dropping a placement email permanently from the happy path.

3. **`ats_match` marks the job `ATS_MATCHED` and triggers calendar sync even when zero users were matched.** `ats_match.py:57` sets the success status unconditionally after the loop; `matched_users` is only logged (`:62-67`). If no user has a `parsed_resume` (or every per-user match threw and was swallowed at `:49-55`), the job is still treated as fully ATS-matched, so `ats_router` proceeds to `calendar_sync` and the job is calendar-synced and the email marked `ATS_MATCHED` despite no match record existing. Demonstrable because the loop has no zero-guard.

4. **`validate_url` domain check accepts attacker-controllable subdomains.** `validate_url.py:59-62` uses `domain.endswith(d)` for `d in {"recruit.thapar.edu"}`, so `evilrecruit.thapar.edu` (or `xrecruit.thapar.edu`) passes validation and is handed to Playwright. Impact is low (internal auth-gated host, and the `login/signin` guard in playwright.py `:56-70`), but the intended exact-domain allowlist is bypassable. Severity low.

5. **`match_resume_job` sends untruncated resume/job text.** `groq.py:254-257` calls `ATS_MATCH_PROMPT.format(resume=parsed_resume, job=parsed_job)` with no `_shrink_text`. If `resume.parsed_resume` is a large serialized dict, this can exceed the model context window → the per-user LLM call fails inside `ats_matching.py:75-78` and is swallowed by the loop's `except: continue` (`:49-55`), so a large-resume user silently gets no ATS match. Lower confidence (depends on stored size/format of `parsed_resume`).

### Recommendation
Fix 1 and 2 first (highest impact): (a) replace/expand the head+tail truncation with a model-aware summarization or increase limits / split into sections so mid-page job fields aren't stripped, and surface a warning when truncation occurs; (b) port the `_extract_json` recovery from `parse_job` into `classify_email` so malformed JSON doesn't fail the whole email. Then address 3 (add a `matched_users==0` guard / distinct status before scheduling calendar sync), 4 (exact-domain equality check via `urlparse` netloc == domain, not `endswith`), and 5 (truncate/serialize resume text in `match_resume_job`). Remove dead artifacts (`constants.py`, `email_classifier.txt`, `classifier_prompt.txt`, `parser_prompt.txt`, and the commented-out block in `email_processor.py:1-24`) to avoid confusion.

### Not covered / Uncertain
- Did not open `calendar_service.py` / `gmail.py` bodies — the calendar event payload and Gmail ingestion are outside the requested scope; `calendar_sync_service` was traced and is self-consistent.
- The exact stored type/length of `resume.parsed_resume` was not verified, so finding 5's severity is inferential.
- Model id `openai/gpt-oss-120b` not validated against Groq's catalog; treated as configured.
- No test of whether `UserRepository.get_all` returns users lazily (N+1 concern for ATS loop) — noted only.

## Compressed Report (what the parent actually received)

<HYDRATION_REPORT>
I'll explore the graph pipeline and AI/prompt subsystem systematically. Let me start by enumerating the scope.Let me read the core graph wiring files first.Now let me read all the nodes in parallel.Now let me read the prompts and the key services.Now let me read the key services: email_processor.py, groq.py, and parser_service.py.Let me read the schemas and the supporting services to complete the picture.Let me check the repositories to verify DB commit behavior, which affects whether saves persist.I have thoroughly read all in-scope files plus the schemas, repositories, and supporting services. Here is the comprehensive report.

## Exploration Report

**Confidence**: HIGH — every in-scope file read whole, plus schemas, repos, and the four downstream services (playwright, ats_matching, calendar_sync_service, service_container) needed to trace DB writes and LLM calls.

**Files Examined**: `app/graph/{state,builder,router,constants,node_utils}.py`, `app/graph/nodes/{load_email,classify_email,extract_link,validate_url,playwright_scraper,parse_job,save_job,ats_match,calendar_sync,finish}.py`, `app/prompts/{email_classifier,job_parser,ats_prompt,resume_parser_prompt}.py` + `.txt` files, `app/services/{email_processor,groq,parser_service,playwright,service_container,ats_matching,calendar_sync_service}.py`, `app/schemas/{email_classification,job,ats_match}.py`, `app/repositories/{job,email,ats_match}.py`.

### 1. Graph architecture & wiring
- **Library**: `langgraph`. `builder.py:20` creates `StateGraph(WorkflowState)`, registers 10 nodes (`:26-52`), and `:105` compiles into `placement_graph` (module-level singleton).
- **State object**: `WorkflowState` is a `TypedDict` (`state.py:6-31`) — keys `email_id`, `email`, `classification`, `recruitsage_url`, `url_valid`, `page_html`, `page_text`, `page_title`, `job`, `job_id`, `status`, `errors`, `calendar_event_id`. All nodes mutate this same dict in place (each returns `state`). `status` is the handshake string driving conditional routing.
- **Flow** (builder.py + router.py):
  1. `START → load_email` (`:57`)
  2. `load_email → classify_email` (`:59`)
  3. `classify_email` → **placement_router** (`:61-64`): `classification is None` or `not is_placement` → `finish`; else → `extract_link` (`router.py:4-14`)
  4. `extract_link → validate_url` (`:66-69`)
  5. `validate_url` → **url_router** (`:71-74`): `url_valid` → `playwright_scraper`, else `finish` (`router.py:17-22`)
  6. `playwright_scraper` → **scrape_router** (`:76-79`): `status=="PAGE_SCRAPED"` → `parse_job`, else `finish` (`router.py:25-30`)
  7. `parse_job` → **parse_router** (`:81-84`): `status=="JOB_PARSED"` → `save_job`, else `finish` (`router.py:33-38`)
  8. `save_job` → **save_router** (`:86-89`): `status in {"JOB_SAVED","JOB_ALREADY_EXISTS"}` → `ats_match`, else `finish` (`router.py:41-49`)
  9. `ats_match` → **ats_router** (`:91-94`): `status=="ATS_MATCHED"` → `calendar_sync`, else `finish` (`router.py:52-57`)
  10. `calendar_sync → finish → END` (`:96-103`)
  - `constants.py` is empty (dead file). Any node not on a happy path short-circuits to `finish`, which is the single terminal that persists the final `status`.

### 2. Nodes
- **load_email** (`load_email.py:5-47`): opens a `SessionLocal`, loads `Email` by `email_id`, and if found copies `id, gmail_message_id, subject, sender, body, links, processed, received_time` into `state["email"]` (`:23-41`). If not found, appends "Email not found" to errors and returns (does NOT set a status). No LLM/external calls.
- **classify_email** (`classify_email.py:15-99`): re-queries the Email, then calls `ServiceContainer.groq().classify_email(subject, sender, body)` (`:50-54`) → sets `state["classification"]`, `state["recruitsage_url"]`, `status="EMAIL_CLASSIFIED"`, and persists `email.processing_stage="EMAIL_CLASSIFIED"` + commit (`:62-64`). On exception: rollback, `status="FAILED"`, sets email stage FAILED. Note it imports but never uses `update_email_stage` (`:7`). Uses Groq LLM; no external calls.
- **extract_link** (`extract_link.py:4-23`): takes `classification.recruitsage_url`; if falsy, scans `state["email"]["links"]` for any containing `"recruit.thapar.edu"`, taking the first with `.rstrip(".")` (`:15-16`). Sets `status="LINK_EXTRACTED"`. Pure in-memory.
- **validate_url** (`validate_url.py:15-111`): `SUPPORTED_DOMAINS={"recruit.thapar.edu"}` (`:8-10`). If no URL → `SKIPPED_NO_RECRUITSAGE_URL`. Parses with `urlparse`, rejects non-http(s) scheme and unsupported domain (`domain.endswith(d)` check `:59-62`); on success sets `url_valid=True`, `status="URL_VALID"`. Every branch calls `update_email_stage` (a `node_utils.py:10-26` helper that opens its own DB session, calls `EmailRepository.update_processing_stage`, logs, closes). No LLM.
- **playwright_scraper** (`playwright_scraper.py:11-73`): calls `playwright_service.scrape(url)` (`:36`) → stores `page_html`, `page_text`, `page_title`, `status="PAGE_SCRAPED"`. The Playwright service (`playwright.py:104-111`) runs async scrape in a thread; `_scrape_async` (`:24-102`) launches headless Chromium, loads persisted `app/auth/storage_state.json` for the authenticated RecruitSage session, navigates (`wait_until="domcontentloaded"`, 60s, 3s settle), detects expired login by checking URL for `login/signin/microsoftonline` (`:56-70`, raises "session expired"), extracts text via BeautifulSoup. External call: Playwright browser.
- **parse_job** (`parse_job.py:11-73`): if no `page_text` → `JOB_PARSE_FAILED`. Calls `ServiceContainer.groq().parse_job(page_text)` (`:40`), stores `state["job"] = job.model_dump()` (`:42`), `status="JOB_PARSED"`. Groq LLM call.
- **save_job** (`save_job.py:12-151`): checks existing job by email via `JobRepository.get_by_email` (`:55-58`). If exists and `_is_blank_job(existing)` (all 13 fields empty, `:12-31`) → `JobRepository.update` and `JOB_SAVED`. If exists non-blank → `JOB_ALREADY_EXISTS` (reuses `existing.id`). Else `JobRepository.create(db, job_data=state["job"], email_id=...)` (`:104-108`) → `JOB_SAVED`. All three branches set `state["job_id"]`. DB writes via repo (each commits internally — verified in job_repository.py `create`/`update`). Note: the two non-creation branches call `EmailRepository.update_processing_stage` directly; the create path does too (`:112-116`). No LLM.
- **ats_match** (`ats_match.py:15-87`): guards `job_id` missing → `ATS_MATCH_FAILED`. Loads ALL users (`UserRepository.get_all`, `:30`), and for each user with a `parsed_resume` calls `ATSMatchingService.match_resume_with_job` (`:42-46`) which itself calls `groq().match_resume_job` (an LLM call per user) and upserts the result (`ats_matching.py:75-89`, repo `upsert_match` commits). Per-user exceptions are swallowed and loop continues (`:49-55`). Sets `status="ATS_MATCHED"` even when `matched_users==0` (`:57`). LLM call per matched user.
- **calendar_sync** (`calendar_sync.py:13-77`): guards `job_id` → `CALENDAR_SYNC_FAILED`. Calls `CalendarSyncService.sync_job` (`:38-41`), stores `state["calendar_event_id"]`, `status="CALENDAR_SYNCED"`. The service (`calendar_sync_service.py:9-46`) creates or updates a Google Calendar event via `CalendarService` and marks the job synced. External call: Google Calendar API.
- **finish** (`finish.py:10-33`): if no status → `FINISHED`; if `status=="EMAIL_CLASSIFIED"` with non-placement classification → `SKIPPED_NON_PLACEMENT` (`:15-20`); otherwise preserves current status. Persists final status via `update_email_stage`, logs errors, returns. Terminal node → END.

### 3. Prompts & output schemas
- **email_classifier** (`prompts/email_classifier.py:1-112`): instructs a "campus placement email classifier" to decide placement-relatedness, extract company/role/RecruitSage URL/deadline, give 0-1 confidence and a reason; lists placement/non-placement examples and demands bare JSON matching the schema. Parsed into **`EmailClassification`** (`schemas/email_classification.py:5-46`: `is_placement`(required bool), `confidence`(0-1), `company`/`role`/`recruitsage_url`/`deadline`(optional str), `reason`(required str)). The prompt is appended with `{format_instructions}` (PydanticOutputParser instructions) in `groq.py:184-185`.
- **job_parser** (`prompts/job_parser.py:1-36`): instructs extraction of 14 fields exactly (company, role, job_type, location, ctc, stipend, minimum_cgpa, batch, application_deadline, eligible_branches, selection_process, skills_required, job_description, apply_url), null for missing, JSON arrays for lists, "Return ONLY valid JSON" + `{format_instructions}`. Parsed into **`Job`** (`schemas/job.py:6-33`).
- **ats_prompt** (`prompts/ats_prompt.py:10-72`): instructs comparing resume vs job, scoring 5 criteria 0-100 + overall, then `matched_skills`/`missing_skills`/`strengths`/`weaknesses`/`suggestions`/`analysis`, "Output ONLY valid JSON", uses `ats_match_parser` (PydanticOutputParser over **`ATSMatchResult`**, `schemas/ats_match.py:6-75`).
- **resume_parser_prompt** (`prompts/resume_parser_prompt.py:4-31`): ATS resume parser, rules against hallucination, empty string/list for missing, parse into `ParsedResume` (used by `groq.parse_resume`, outside graph pipeline).
- **Stale/unused prompt files**: `email_classifier.txt` (111 lines, duplicates the .py content but is NOT imported anywhere), `classifier_prompt.txt` (empty file), `parser_prompt.txt` (63 lines — an older field list incl. interview/test dates, duration, backlogs that do NOT match the `Job` schema; also unused). Code only uses the `.py` modules. Dead artifacts.
- **Output-parsing gap**: the classifier prompt demands bare JSON with no code fences, but `groq.classify_email` (`groq.py:214-220`) has NO recovery if the model returns fenced/extra-wrapped JSON — it just raises `ValueError`. By contrast `parse_job` (`groq.py:112-152`) has a robust `_extract_json` fallback stripping ```json fences / first {…} or […]. This asymmetry matters (see Findings).

### 4. EmailProcessor.process (entry point)
`email_processor.py:37-89`. There is an OLD commented-out `EmailProcessor` at the top (`:1-24`) that the re-implementation replaces. The live `process(email_id)`:
1. Opens a DB session, calls `EmailRepository.mark_processing(db, email_id)` → sets stage `"EMAIL_PROCESSING"` (`:46`), closes session.
2. Builds `initial_state` (all `None`/`False`/`[]`, `status="GRAPH_STARTED"`) — note it does **not** initialize the `calendar_event_id` key that `WorkflowState` declares.
3. `result = placement_graph.invoke(initial_state)` (`:80`) — synchronous langgraph run.
4. Logs and returns the final state dict.
`ServiceContainer` (`service_container.py:5-37`) lazily holds singletons; `groq()` raises `RuntimeError` if `initialize()` was never called. Note `classify_email_node`, `parse_job_node`, and `ats_matching` all call `ServiceContainer.groq()` directly, so `initialize()` must have run before `process`.

### 5. Groq service (`groq.py`)
- **Model**: `ChatGroq(api_key=os.getenv("GROQ_API_KEY"), model="openai/gpt-oss-120b", temperature=0)` (`:42-46`). Single model for all four LLM tasks.
- **Methods**: `parse_job(page_text)` (`:84-168`) — shrinks text to 12000 chars, builds a ChatPromptTemplate (system job prompt + format_instructions; human "Page text"), `prompt | llm`, invokes, parses with `self.job_parser` (PydanticOutputParser over `Job`), with the `_extract_json` fenced/raw recovery fallback, then a non-empty sanity check (`:154-166`) raising `ValueError("Parsed job is empty.")` if none of a short field list is present. `classify_email(subject, sender, body)` (`:169-220`) — shrinks body to 6000 chars, same chain pattern, parses with `self.parser` (over `EmailClassification`), no recovery fallback. `parse_resume(resume_text)` (`:222-242`) and `match_resume_job(parsed_resume, parsed_job)` (`:244-261`) — plain `llm.invoke(prompt.format(...))` with Pydantic parsing; note `match_resume_job` passes the resume/job dicts straight into `.format()` with **no `_shrink_text` truncation**. Helpers: `_normalize_text` collapses 3+ newlines; `_shrink_text` keeps head 80% + tail 20% around a `[TRUNCATED FOR MODEL LIMIT]` marker (`:54-82`). There are duplicate imports (`PydanticOutputParser` 3×, `ChatPromptTemplate` 2×) — cosmetic.

### Findings (ranked by demonstrable production impact)

1. **`_shrink_text` head+tail truncation can silently drop the exact data the LLM must extract → incomplete jobs or skipped emails.** `groq.py:72-82` keeps only the first 80% and last 20% of the body/page. In `parse_job` (`MAX_PAGE_TEXT_CHARS=12000`, `:85-88`) and `classify_email` (`MAX_EMAIL_BODY_CHARS=6000`, `:175-178`), any company/role/CTC/deadline/RecruitSage-URL that sits in the middle of a long placement page or email is physically removed before the model sees it. The parser then either produces partial data that passes the `parse_job` non-empty check and is **saved as a correct-looking but incomplete Job** (`:154-166` only guards against *all* of a short field subset being empty), or the classifier returns `recruitsage_url=null`/`is_placement=false` and the whole email is routed to `finish` and skipped. This is the clearest path to an incorrect outcome: no error surfaces, the truncation marker is invisible to any consumer.

2. **`classify_email` has no JSON-extraction recovery while `parse_job` does → a single fenced/verbose classification output fails the entire email.** `groq.py:214-220` wraps the bare parse in a try/except that immediately raises `ValueError`; there is no `_extract_json` fallback equivalent to `:120-152`. `parse_job` was hardened for exactly this failure mode, so the same model is known to emit non-bare JSON — making it likely the classifier will too, turning a recoverable formatting issue into `status="FAILED"` (classify_email_node `:74-95`) and dropping a placement email permanently from the happy path.

3. **`ats_match` marks the job `ATS_MATCHED` and triggers calendar sync even when zero users were matched.** `ats_match.py:57` sets the success status unconditionally after the loop; `matched_users` is only logged (`:62-67`). If no user has a `parsed_resume` (or every per-user match threw and was swallowed at `:49-55`), the job is still treated as fully ATS-matched, so `ats_router` proceeds to `calendar_sync` and the job is calendar-synced and the email marked `ATS_MATCHED` despite no match record existing. Demonstrable because the loop has no zero-guard.

4. **`validate_url` domain check accepts attacker-controllable subdomains.** `validate_url.py:59-62` uses `domain.endswith(d)` for `d in {"recruit.thapar.edu"}`, so `evilrecruit.thapar.edu` (or `xrecruit.thapar.edu`) passes validation and is handed to Playwright. Impact is low (internal auth-gated host, and the `login/signin` guard in playwright.py `:56-70`), but the intended exact-domain allowlist is bypassable. Severity low.

5. **`match_resume_job` sends untruncated resume/job text.** `groq.py:254-257` calls `ATS_MATCH_PROMPT.format(resume=parsed_resume, job=parsed_job)` with no `_shrink_text`. If `resume.parsed_resume` is a large serialized dict, this can exceed the model context window → the per-user LLM call fails inside `ats_matching.py:75-78` and is swallowed by the loop's `except: continue` (`:49-55`), so a large-resume user silently gets no ATS match. Lower confidence (depends on stored size/format of `parsed_resume`).

### Recommendation
Fix 1 and 2 first (highest impact): (a) replace/expand the head+tail truncation with a model-aware summarization or increase limits / split into sections so mid-page job fields aren't stripped, and surface a warning when truncation occurs; (b) port the `_extract_json` recovery from `parse_job` into `classify_email` so malformed JSON doesn't fail the whole email. Then address 3 (add a `matched_users==0` guard / distinct status before scheduling calendar sync), 4 (exact-domain equality check via `urlparse` netloc == domain, not `endswith`), and 5 (truncate/serialize resume text in `match_resume_job`). Remove dead artifacts (`constants.py`, `email_classifier.txt`, `classifier_prompt.txt`, `parser_prompt.txt`, and the commented-out block in `email_processor.py:1-24`) to avoid confusion.

### Not covered / Uncertain
- Did not open `calendar_service.py` / `gmail.py` bodies — the calendar event payload and Gmail ingestion are outside the requested scope; `calendar_sync_service` was traced and is self-consistent.
- The exact stored type/length of `resume.parsed_resume` was not verified, so finding 5's severity is inferential.
- Model id `openai/gpt-oss-120b` not validated against Groq's catalog; treated as configured.
- No test of whether `UserRepository.get_all` returns users lazily (N+1 concern for ATS loop) — noted only.

---
[Exploration: Explore (deepseek-v4-flash) | 89372ms | 8 turns | 38 tools | 35054in/10485out tokens | status: completed]
</HYDRATION_REPORT>

CRITICAL: Write your final answer DIRECTLY from the findings above. Do NOT re-page files the sub-agent already covered (no whole-file skeleton/symbols/read on those paths). To confirm one specific cited line, a narrow sb_read_code range (<=40 lines) is allowed. Files the report did NOT cover stay fully readable — locate them with superbrain_listDirectory / superbrain_search instead of guessing.
