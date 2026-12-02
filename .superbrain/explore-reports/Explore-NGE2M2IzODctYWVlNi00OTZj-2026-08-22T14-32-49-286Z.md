# Sub-Agent Report Trace

- **Agent**: Explore
- **Session**: /NGE2M2IzODctYWVlNi00OTZjLTkwMmYtYzc4MzY5ZTRhZjA4
- **Raw report chars**: 16318
- **Compressed (delivered to parent) chars**: 17214
- **Distinct files mentioned in raw report**: 33

## Spawn Prompt (what the parent asked)

Explore the DATA LAYER of this FastAPI Python project at e:\resuai. Read ALL files in these directories: app/models/ (ats_match.py, emails.py, job.py, resume.py, users.py), app/schemas/ (all files), app/repositories/ (all files), app/database/ (base.py, dependencies.py, init_db.py, session.py), alembic/env.py and alembic/versions/ files, app/core/config.py and app/core/logging.py. Also read root files backfill_blank_jobs.py and reset_db.py.

Report a thorough summary covering:
1. Every DB model (table name, columns, types, relationships, indexes) and what domain entity it represents.
2. Every Pydantic schema and what it's used for (request/response).
3. Each repository class: its methods, what queries they run, and which model they wrap.
4. The database setup (engine, session factory, how tables are created, migration approach, any data init seeding).
5. Config and logging setup.

Quote key signatures (file_path:line_number). Be comprehensive — this report is the basis for deep understanding.

## Raw Report (what the sub-agent produced, pre-compression)

I'll start by enumerating the target directories and root files.Now let me read all the files in parallel. Starting with models, database, core, and alembic.Now the schemas, repositories, and root files.Let me verify migration wiring (alembic.ini) and where table creation is invoked.I have read all files in scope. Here is the comprehensive data-layer report.

## Exploration Report

**Confidence**: HIGH — read every file in the named scope end-to-end, plus the migration wiring (`alembic.ini`, `main.py` startup path) needed to prove the findings.

**Files Examined**: `app/models/{ats_match,emails,job,resume,users}.py`, all 7 `app/schemas/*.py`, all 6 `app/repositories/*.py`, `app/database/{base,dependencies,init_db,session}.py`, `alembic/env.py`, `alembic.ini`, `app/core/{config,logging}.py`, root `backfill_blank_jobs.py`, `reset_db.py`, plus `app/main.py:50-80` (startup) to confirm where tables are created.

**Key Tool Path**: listDirectory → readFiles → search(create_tables/ini) → readFile(main.py)

---

### 1. DB Models (all extend `app.database.base.Base` = `DeclarativeBase`, PostgreSQL JSONB throughout)

**User** — `app/models/users.py:8`, table `users`.
Columns: `id` (Integer PK, indexed); `name` (String, NOT NULL); `email` (String, UNIQUE, NOT NULL, indexed); `phone`, `college`, `branch` (String); `cgpa` (Float); `graduation_year` (Integer); `linkedin_url`, `github_url` (String); `created_at`/`updated_at` (DateTime(timezone=True), `server_default=func.now()`, updated_at `onupdate`). Relationship: one `resume` (uselist=False, back_populates="user", `cascade="all, delete-orphan"`). Represents a student/candidate.

**Resume** — `app/models/resume.py:19`, table `resumes`.
Columns: `id` (PK, indexed); `user_id` (Integer FK→users.id, UNIQUE, NOT NULL — one resume per user); `file_name`, `file_path` (String, NOT NULL); `resume_text` (Text, nullable); `parsed_resume` (JSONB); `parser_version` (String); `last_parsed_at` (DateTime(tz)); `ats_score` (Integer); `resume_feedback` (JSONB); `created_at`/`updated_at` (DateTime(tz)). Relationships: `user` (back_populates="resume"), `ats_matches` (back_populates="resume", `cascade="all, delete-orphan"`). Represents a user's uploaded resume + its parse/ATS artifacts.

**Job** — `app/models/job.py:18`, table `jobs`.
Columns: `id` (PK, indexed); `email_id` (Integer FK→emails.id, `ondelete=CASCADE`, NOT NULL, **UNIQUE** — one job per email); `company`, `role`, `job_type`, `location`, `ctc`, `stipend`, `minimum_cgpa`, `batch`, `application_deadline` (String); `eligible_branches`, `selection_process`, `skills_required` (JSONB, default list); `job_description` (Text); `apply_url`, `calendar_event_id` (String); `calendar_synced` (Boolean, default False); `created_at`/`updated_at` (DateTime(tz), updated_at `onupdate`). Relationships: `email` (plain), `ats_matches` (back_populates="job", `cascade="all, delete-orphan"`). Helper `to_parsed_job()` (job.py:106) returns a dict (lists defaulted to `[]`, strings to `""`) for ATS/LLM. Represents a parsed job posting.

**Email** — `app/models/emails.py:13`, table `emails`.
Columns: `id` (PK, indexed); `gmail_message_id` (String, **UNIQUE**, NOT NULL); `subject`, `sender` (String); `body` (Text); `links` (JSONB, NOT NULL, default list); `received_time` (DateTime, no tz); `processed` (Boolean, default False); `processing_stage` (String, default "EMAIL_SAVED"); `created_at` (DateTime, `server_default=func.now()`). **No relationships defined.** Represents an ingested Gmail message driving the pipeline (via `processing_stage` state machine).

**ATSMatch** — `app/models/ats_match.py:18`, table `ats_matches`.
Columns: `id` (PK, indexed); `resume_id` (FK→resumes.id, `ondelete=CASCADE`, NOT NULL); `job_id` (FK→jobs.id, `ondelete=CASCADE`, NOT NULL); `overall_score`, `skill_score`, `experience_score`, `education_score`, `keyword_score`, `certification_score` (Integer, all NOT NULL); `matched_skills`, `missing_skills`, `suggestions` (JSONB, nullable); `analysis` (Text, nullable); `created_at` (DateTime(tz), server_default now). Relationships: `resume`, `job` (both back_populates="ats_matches"). `__table_args__` UniqueConstraint `uq_resume_job_match` on (resume_id, job_id) (ats_match.py:125-131). Represents the ATS resume-vs-job match result.

### 2. Pydantic Schemas (all in `app/schemas/`)

**users.py** — `UserCreate` (users.py:4, create request: name/email required, all others optional), `UserUpdate` (users.py:25, all optional, for PATCH), `UserResponse` (users.py:44, `from_attributes=True`, read model).

**resume.py** — `ResumeResponse` (resume.py:7, `from_attributes=True`): id, user_id, file_name/path, resume_text, parsed_resume (dict), parser_version, last_parsed_at, ats_score, resume_feedback (dict), created/updated_at. Response-only.

**parsed_resume.py** — Structured parser output: `Education` (degree, institution, cgpa, start/end_year), `Experience` (company, role, duration, description), `Project` (title, description, technologies), and `ParsedResume` (name, email, phone, linkedin/github/portfolio/location/summary, skills, education[], experience[], projects[], certifications[], achievements[], languages[]) — a document model, used as the shape stored into `resume.parsed_resume` JSONB.

**job.py** — `Job` (job.py:6): the parsed-job payload (company, role, job_type, location, ctc, stipend, minimum_cgpa, batch, application_deadline, eligible_branches[], selection_process[], job_description, skills_required[], apply_url). Input/LLM-output model.

**job_response.py** — `JobResponse` (job_response.py:6, `ConfigDict(from_attributes=True)`): matches Job fields **plus** `calendar_event_id` (default None), `calendar_synced` (default False), `created_at`. API read model.

**email_classification.py** — `EmailClassification` (email_classification.py:5): `is_placement` (bool), `confidence` (float 0–1), `company`, `role`, `recruitsage_url`, `deadline` (optional), `reason` (required). LLM structured output for classifying an email; not persisted directly to a table.

**ats_match.py** — `ATSMatchResult` (ats_match.py:6): Groq-generated analysis — six integer scores all validated `ge=0, le=100`, `matched_skills`/`missing_skills`/`strengths`/`weaknesses`/`suggestions` (list[str]), `analysis` (Optional[str]). `ATSMatchResponse` (ats_match.py:82, `from_attributes=True`): id, resume_id, job_id, six scores, matched/missing_skills, suggestions, analysis, created_at.

### 3. Repositories (`app/repositories/`, all staticmethod classes)

**UserRepository** (user_repository.py:7) — wraps `User`.
`create(db, UserCreate)` builds `User(**user.model_dump())`, add/commit/refresh; `get(db,user_id)` PK lookup; `get_by_email(db,email)` exact match; `get_all(db)`; `update(db,user_id,UserUpdate)` applies `model_dump(exclude_unset=True)` via setattr, commits (returns None if user missing).

**ResumeRepository** (resume_repository.py:8) — wraps `Resume`.
`get_all`; `get_by_id`; `get_by_user_id` (all PK/FK filters, `.first()`); `create(db,user_id,file_name,file_path)`; `delete(db,resume_id)`; `update_resume_file(db,user_id,filename,filepath)` — also **resets** resume_text, parsed_resume, parser_version, last_parsed_at, ats_score, resume_feedback to None (invalidating stale parsing, resume_repository.py:100-106); `update_resume_text`; `save_parsed_resume(db,resume_id,parsed_resume,parser_version)` sets `parsed_resume.model_dump()`, parser_version, `last_parsed_at=datetime.utcnow()`; `get_parsed_resume(db,user_id)` returns `resume.parsed_resume`.

**JobRepository** (job_repository.py:6) — wraps `Job`.
`update(db,job,job_data:dict)` setattr-loop+commit; `create(db,job_data,email_id)` → `Job(email_id=email_id, **job_data)` (no IntegrityError guard despite `email_id` unique); `get_by_email` (`.first()`); `get_all` (created_at desc); `get_by_id`; `get_latest(limit=10)`; `get_by_company` (case-insensitive `ilike`); `search(company,role,batch)` building ilike filters; `mark_calendar_synced(db,job,event_id)` sets event_id + `calendar_synced=True`; `clear_calendar_sync` sets both back.

**EmailRepository** (email_repository.py:19) — wraps `Email`.
Module constant `RETRYABLE_STAGES` (email_repository.py:7-16) = EMAIL_SAVED/PROCESSING/CLASSIFIED/INVALID_URL/SCRAPE_FAILED/JOB_PARSE_FAILED/JOB_SAVE_FAILED/FAILED. `update_processing_stage(db,email_id,stage)` sets stage, commits (returns None if missing); `get_unprocessed` → emails whose stage `in_(RETRYABLE_STAGES)`, oldest first; `get_processing` (stage == "EMAIL_PROCESSING"); `get_by_gmail_id`; `create(db,email_data:dict)` → `Email(**email_data)`, **on IntegrityError rolls back and returns the existing email fetched by `gmail_message_id`** (dedupe by unique gmail id); `get_all`; `mark_processing` (delegates to update_processing_stage "EMAIL_PROCESSING").

**ATSMatchRepository** (ats_match.py:7) — wraps `ATSMatch`.
`create_match(db,resume_id,job_id,ATSMatchResult)` → persists the six scores, matched/missing_skills, suggestions, analysis, add/commit/refresh; `get_by_id`; `upsert_match(db,resume_id,job_id,result)` queries (resume_id,job_id), creates new if absent, then overwrites all fields and commits — **no IntegrityError handling**; `get_all_for_resume`; `get_all_for_job`; `delete(match_id)` returns bool.

**save_parsed_resume.py** — empty placeholder file (single blank line). No content, no imports, nothing to run.

### 4. Database Setup

- **Engine/Session** — `app/database/session.py:6-15`: `create_engine(settings.DATABASE_URL, echo=False)`; `SessionLocal = sessionmaker(autoflush=False, autocommit=False, bind=engine)`. Default pool, no pooling config.
- **Dependency** — `app/database/dependencies.py:8`: `get_db()` yields a `SessionLocal()` and closes it in `finally` (FastAPI DI).
- **Base** — `app/database/base.py:3`: bare `class Base(DeclarativeBase)`.
- **Table creation** — `init_db.py:11` `create_tables()` runs `Base.metadata.create_all(bind=engine)`, importing all 5 models. Called at **startup** in `app/main.py:58`. No `checkfirst`-free concerns; create_all is idempotent. **No data seeding anywhere** — init_db only creates schema.
- **Migration approach** — Alembic is present but **effectively non-functional / unused**:
  - `alembic/env.py:21` — `target_metadata = None` (never wired to `Base.metadata`), so `autogenerate` cannot work.
  - `alembic/versions/` is **empty** — zero revision files.
  - `alembic.ini:89` — `sqlalchemy.url = driver://user:pass@localhost/dbname` is a placeholder; env.py never loads `settings.DATABASE_URL`, and `env.py:42` `config.get_main_option("sqlalchemy.url")` would return that bogus placeholder.
  - Net: real schema is managed solely by `create_all` at startup; Alembic as configured would either error (offline, bad URL) or produce nothing (online, no target_metadata, no versions).
- **reset_db.py** — uses `engine.begin()` and `TRUNCATE TABLE <all tables> RESTART IDENTITY CASCADE` (reset_db.py:17), dropping all data, resetting identities; not schema-destructive. Only affects tables with `schema is None`.
- **backfill_blank_jobs.py** — `main()` opens `SessionLocal`, pulls all jobs via `JobRepository.get_all`, filters those where **all** of company/role/job_type/location/ctc/stipend/minimum_cgpa/batch/application_deadline/job_description/apply_url/eligible_branches/selection_process/skills_required are falsy (`_is_blank_job`, backfill_blank_jobs.py:6), then re-runs `EmailProcessor.process(job.email_id)` for each. One-off data-repair script (imports `app.services.email_processor.EmailProcessor`, outside scope).

### 5. Config & Logging

- **config.py** — plain class, **not pydantic-settings**. `load_dotenv()` then `Settings` with `APP_NAME="Placement Copilot"`, `VERSION="1.0"`, and `DATABASE_URL = os.getenv("DATABASE_URL")` (config.py:9) — read once at import into module singleton `settings`. **No validation/default**: if the env var is missing, `settings.DATABASE_URL` is `None` and `create_engine(None)` fails at import time.
- **logging.py** — `configure_logging()` (logging.py:4): if the root logger already has handlers, returns immediately; otherwise `basicConfig(level=INFO, format="%(asctime)s %(levelname)s [%(name)s] %(message)s")`. Called once in `main.py:30` at import.

---

### Ranked Findings (production impact)

1. **Alembic migrations are non-functional and unused — schema exists only via `create_all` at startup** (alembic/env.py:21 `target_metadata=None`; empty `versions/`; alembic.ini:89 placeholder URL). Demonstrable: running `alembic upgrade head` cannot work (no target metadata, no revision files, wrong URL). Impact: **no versioned/migratable schema**; any schema change to a populated DB will not be applied — create_all only creates *new* tables and never alters existing ones. On an existing deployed DB, adding a column/model changes nothing unless tables are dropped. This is the highest-severity data-layer issue: a real operational failure path for schema evolution, not merely debt.

2. **ATS analysis data `strengths` and `weaknesses` are silently dropped** — `ATSMatchResult` (ats_match.py:57, 62) produces them, but neither `ATSMatch` model nor `ATSMatchResponse` has those columns/fields, and `ATSMatchRepository.create_match`/`upsert_match` (ats_match.py:17-34, 72-88) never persist them. Groq's strengths/weaknesses output is discarded with no error. Demonstrable data loss of generated analysis; the API response is consistent (also omits them) so it's not a crash, but the LLM's per-skill reasoning is unrecoverable.

3. **No uniqueness protection on writes that carry UNIQUE constraints** — `JobRepository.create` (job_repository.py:23-37) inserts against `email_id UNIQUE` with no IntegrityError guard, and `ATSMatchRepository.upsert_match` (ats_match.py:62-93) does query-then-insert against the `(resume_id, job_id)` UniqueConstraint with no IntegrityError handling. Under concurrent/repeated processing both can raise an unhandled `IntegrityError`. (Contrast: `EmailRepository.create` does guard with rollback+dedupe.) Impact is a real but concurrency-dependent failure.

4. **`save_parsed_resume` writes a naive timestamp into a timezone-aware column** — resume_repository.py:157 uses `datetime.utcnow()` (naive) for `resume.last_parsed_at` which is `DateTime(timezone=True)` (resume.py:65). Minor data-correctness/timezone inconsistency (naive UTC stored against a tz-aware column), and `datetime.utcnow()` is deprecated.

5. **Empty placeholder repository file** — `app/repositories/save_parsed_resume.py` contains one blank line and nothing else (the actual method lives in `ResumeRepository.save_parsed_resume`). Dead file; a future import would silently get nothing.

6. **Config fragility** — config.py:9 reads `DATABASE_URL` via plain `os.getenv` with no default/validation (and the class isn't pydantic-settings); a missing env var yields `None` and crashes `create_engine` at import with a confusing error.

7. **No data seeding** — init_db.py only creates schema; there is no seed/bootstrapping, so a fresh DB starts fully empty.

### Recommendation
For deep understanding: treat **startup `create_all`** (main.py:58 → init_db.py:13) as the *only* active schema mechanism; ignore Alembic for runtime behavior. To act: either (a) properly wire Alembic (`target_metadata=Base.metadata`, real URL from settings, generate an initial revision) for versioned migrations, or (b) drop Alembic entirely. Add `strengths`/`weaknesses` columns + response fields if that ATS data is wanted, add IntegrityError guards to `JobRepository.create`/`ATSMatchRepository.upsert_match`, and replace `datetime.utcnow()` with tz-aware `datetime.now(timezone.utc)`.

### Not covered / Uncertain
- Did not read the service layer that *drives* these repositories (`app/services/email_processor.py`, `service_container.py`, ATS service), so I could not confirm exact call sites/ordering of the write methods or whether `JobRepository.create`'s IntegrityError path is actually reachable in practice — severity on finding #3 is inferred from the constraints + lack of guards, not from a live trace.
- Did not read `app/api/*` routers to confirm every schema's request/response wiring; schema roles labeled from their field shapes and `from_attributes` flags.
- `app/scheduler/email_scheduler.py` (imported in main.py) not read — out of the named data-layer scope.

## Compressed Report (what the parent actually received)

<HYDRATION_REPORT>
I'll start by enumerating the target directories and root files.Now let me read all the files in parallel. Starting with models, database, core, and alembic.Now the schemas, repositories, and root files.Let me verify migration wiring (alembic.ini) and where table creation is invoked.I have read all files in scope. Here is the comprehensive data-layer report.

## Exploration Report

**Confidence**: HIGH — read every file in the named scope end-to-end, plus the migration wiring (`alembic.ini`, `main.py` startup path) needed to prove the findings.

**Files Examined**: `app/models/{ats_match,emails,job,resume,users}.py`, all 7 `app/schemas/*.py`, all 6 `app/repositories/*.py`, `app/database/{base,dependencies,init_db,session}.py`, `alembic/env.py`, `alembic.ini`, `app/core/{config,logging}.py`, root `backfill_blank_jobs.py`, `reset_db.py`, plus `app/main.py:50-80` (startup) to confirm where tables are created.

**Key Tool Path**: listDirectory → readFiles → search(create_tables/ini) → readFile(main.py)

---

### 1. DB Models (all extend `app.database.base.Base` = `DeclarativeBase`, PostgreSQL JSONB throughout)

**User** — `app/models/users.py:8`, table `users`.
Columns: `id` (Integer PK, indexed); `name` (String, NOT NULL); `email` (String, UNIQUE, NOT NULL, indexed); `phone`, `college`, `branch` (String); `cgpa` (Float); `graduation_year` (Integer); `linkedin_url`, `github_url` (String); `created_at`/`updated_at` (DateTime(timezone=True), `server_default=func.now()`, updated_at `onupdate`). Relationship: one `resume` (uselist=False, back_populates="user", `cascade="all, delete-orphan"`). Represents a student/candidate.

**Resume** — `app/models/resume.py:19`, table `resumes`.
Columns: `id` (PK, indexed); `user_id` (Integer FK→users.id, UNIQUE, NOT NULL — one resume per user); `file_name`, `file_path` (String, NOT NULL); `resume_text` (Text, nullable); `parsed_resume` (JSONB); `parser_version` (String); `last_parsed_at` (DateTime(tz)); `ats_score` (Integer); `resume_feedback` (JSONB); `created_at`/`updated_at` (DateTime(tz)). Relationships: `user` (back_populates="resume"), `ats_matches` (back_populates="resume", `cascade="all, delete-orphan"`). Represents a user's uploaded resume + its parse/ATS artifacts.

**Job** — `app/models/job.py:18`, table `jobs`.
Columns: `id` (PK, indexed); `email_id` (Integer FK→emails.id, `ondelete=CASCADE`, NOT NULL, **UNIQUE** — one job per email); `company`, `role`, `job_type`, `location`, `ctc`, `stipend`, `minimum_cgpa`, `batch`, `application_deadline` (String); `eligible_branches`, `selection_process`, `skills_required` (JSONB, default list); `job_description` (Text); `apply_url`, `calendar_event_id` (String); `calendar_synced` (Boolean, default False); `created_at`/`updated_at` (DateTime(tz), updated_at `onupdate`). Relationships: `email` (plain), `ats_matches` (back_populates="job", `cascade="all, delete-orphan"`). Helper `to_parsed_job()` (job.py:106) returns a dict (lists defaulted to `[]`, strings to `""`) for ATS/LLM. Represents a parsed job posting.

**Email** — `app/models/emails.py:13`, table `emails`.
Columns: `id` (PK, indexed); `gmail_message_id` (String, **UNIQUE**, NOT NULL); `subject`, `sender` (String); `body` (Text); `links` (JSONB, NOT NULL, default list); `received_time` (DateTime, no tz); `processed` (Boolean, default False); `processing_stage` (String, default "EMAIL_SAVED"); `created_at` (DateTime, `server_default=func.now()`). **No relationships defined.** Represents an ingested Gmail message driving the pipeline (via `processing_stage` state machine).

**ATSMatch** — `app/models/ats_match.py:18`, table `ats_matches`.
Columns: `id` (PK, indexed); `resume_id` (FK→resumes.id, `ondelete=CASCADE`, NOT NULL); `job_id` (FK→jobs.id, `ondelete=CASCADE`, NOT NULL); `overall_score`, `skill_score`, `experience_score`, `education_score`, `keyword_score`, `certification_score` (Integer, all NOT NULL); `matched_skills`, `missing_skills`, `suggestions` (JSONB, nullable); `analysis` (Text, nullable); `created_at` (DateTime(tz), server_default now). Relationships: `resume`, `job` (both back_populates="ats_matches"). `__table_args__` UniqueConstraint `uq_resume_job_match` on (resume_id, job_id) (ats_match.py:125-131). Represents the ATS resume-vs-job match result.

### 2. Pydantic Schemas (all in `app/schemas/`)

**users.py** — `UserCreate` (users.py:4, create request: name/email required, all others optional), `UserUpdate` (users.py:25, all optional, for PATCH), `UserResponse` (users.py:44, `from_attributes=True`, read model).

**resume.py** — `ResumeResponse` (resume.py:7, `from_attributes=True`): id, user_id, file_name/path, resume_text, parsed_resume (dict), parser_version, last_parsed_at, ats_score, resume_feedback (dict), created/updated_at. Response-only.

**parsed_resume.py** — Structured parser output: `Education` (degree, institution, cgpa, start/end_year), `Experience` (company, role, duration, description), `Project` (title, description, technologies), and `ParsedResume` (name, email, phone, linkedin/github/portfolio/location/summary, skills, education[], experience[], projects[], certifications[], achievements[], languages[]) — a document model, used as the shape stored into `resume.parsed_resume` JSONB.

**job.py** — `Job` (job.py:6): the parsed-job payload (company, role, job_type, location, ctc, stipend, minimum_cgpa, batch, application_deadline, eligible_branches[], selection_process[], job_description, skills_required[], apply_url). Input/LLM-output model.

**job_response.py** — `JobResponse` (job_response.py:6, `ConfigDict(from_attributes=True)`): matches Job fields **plus** `calendar_event_id` (default None), `calendar_synced` (default False), `created_at`. API read model.

**email_classification.py** — `EmailClassification` (email_classification.py:5): `is_placement` (bool), `confidence` (float 0–1), `company`, `role`, `recruitsage_url`, `deadline` (optional), `reason` (required). LLM structured output for classifying an email; not persisted directly to a table.

**ats_match.py** — `ATSMatchResult` (ats_match.py:6): Groq-generated analysis — six integer scores all validated `ge=0, le=100`, `matched_skills`/`missing_skills`/`strengths`/`weaknesses`/`suggestions` (list[str]), `analysis` (Optional[str]). `ATSMatchResponse` (ats_match.py:82, `from_attributes=True`): id, resume_id, job_id, six scores, matched/missing_skills, suggestions, analysis, created_at.

### 3. Repositories (`app/repositories/`, all staticmethod classes)

**UserRepository** (user_repository.py:7) — wraps `User`.
`create(db, UserCreate)` builds `User(**user.model_dump())`, add/commit/refresh; `get(db,user_id)` PK lookup; `get_by_email(db,email)` exact match; `get_all(db)`; `update(db,user_id,UserUpdate)` applies `model_dump(exclude_unset=True)` via setattr, commits (returns None if user missing).

**ResumeRepository** (resume_repository.py:8) — wraps `Resume`.
`get_all`; `get_by_id`; `get_by_user_id` (all PK/FK filters, `.first()`); `create(db,user_id,file_name,file_path)`; `delete(db,resume_id)`; `update_resume_file(db,user_id,filename,filepath)` — also **resets** resume_text, parsed_resume, parser_version, last_parsed_at, ats_score, resume_feedback to None (invalidating stale parsing, resume_repository.py:100-106); `update_resume_text`; `save_parsed_resume(db,resume_id,parsed_resume,parser_version)` sets `parsed_resume.model_dump()`, parser_version, `last_parsed_at=datetime.utcnow()`; `get_parsed_resume(db,user_id)` returns `resume.parsed_resume`.

**JobRepository** (job_repository.py:6) — wraps `Job`.
`update(db,job,job_data:dict)` setattr-loop+commit; `create(db,job_data,email_id)` → `Job(email_id=email_id, **job_data)` (no IntegrityError guard despite `email_id` unique); `get_by_email` (`.first()`); `get_all` (created_at desc); `get_by_id`; `get_latest(limit=10)`; `get_by_company` (case-insensitive `ilike`); `search(company,role,batch)` building ilike filters; `mark_calendar_synced(db,job,event_id)` sets event_id + `calendar_synced=True`; `clear_calendar_sync` sets both back.

**EmailRepository** (email_repository.py:19) — wraps `Email`.
Module constant `RETRYABLE_STAGES` (email_repository.py:7-16) = EMAIL_SAVED/PROCESSING/CLASSIFIED/INVALID_URL/SCRAPE_FAILED/JOB_PARSE_FAILED/JOB_SAVE_FAILED/FAILED. `update_processing_stage(db,email_id,stage)` sets stage, commits (returns None if missing); `get_unprocessed` → emails whose stage `in_(RETRYABLE_STAGES)`, oldest first; `get_processing` (stage == "EMAIL_PROCESSING"); `get_by_gmail_id`; `create(db,email_data:dict)` → `Email(**email_data)`, **on IntegrityError rolls back and returns the existing email fetched by `gmail_message_id`** (dedupe by unique gmail id); `get_all`; `mark_processing` (delegates to update_processing_stage "EMAIL_PROCESSING").

**ATSMatchRepository** (ats_match.py:7) — wraps `ATSMatch`.
`create_match(db,resume_id,job_id,ATSMatchResult)` → persists the six scores, matched/missing_skills, suggestions, analysis, add/commit/refresh; `get_by_id`; `upsert_match(db,resume_id,job_id,result)` queries (resume_id,job_id), creates new if absent, then overwrites all fields and commits — **no IntegrityError handling**; `get_all_for_resume`; `get_all_for_job`; `delete(match_id)` returns bool.

**save_parsed_resume.py** — empty placeholder file (single blank line). No content, no imports, nothing to run.

### 4. Database Setup

- **Engine/Session** — `app/database/session.py:6-15`: `create_engine(settings.DATABASE_URL, echo=False)`; `SessionLocal = sessionmaker(autoflush=False, autocommit=False, bind=engine)`. Default pool, no pooling config.
- **Dependency** — `app/database/dependencies.py:8`: `get_db()` yields a `SessionLocal()` and closes it in `finally` (FastAPI DI).
- **Base** — `app/database/base.py:3`: bare `class Base(DeclarativeBase)`.
- **Table creation** — `init_db.py:11` `create_tables()` runs `Base.metadata.create_all(bind=engine)`, importing all 5 models. Called at **startup** in `app/main.py:58`. No `checkfirst`-free concerns; create_all is idempotent. **No data seeding anywhere** — init_db only creates schema.
- **Migration approach** — Alembic is present but **effectively non-functional / unused**:
  - `alembic/env.py:21` — `target_metadata = None` (never wired to `Base.metadata`), so `autogenerate` cannot work.
  - `alembic/versions/` is **empty** — zero revision files.
  - `alembic.ini:89` — `sqlalchemy.url = driver://user:pass@localhost/dbname` is a placeholder; env.py never loads `settings.DATABASE_URL`, and `env.py:42` `config.get_main_option("sqlalchemy.url")` would return that bogus placeholder.
  - Net: real schema is managed solely by `create_all` at startup; Alembic as configured would either error (offline, bad URL) or produce nothing (online, no target_metadata, no versions).
- **reset_db.py** — uses `engine.begin()` and `TRUNCATE TABLE <all tables> RESTART IDENTITY CASCADE` (reset_db.py:17), dropping all data, resetting identities; not schema-destructive. Only affects tables with `schema is None`.
- **backfill_blank_jobs.py** — `main()` opens `SessionLocal`, pulls all jobs via `JobRepository.get_all`, filters those where **all** of company/role/job_type/location/ctc/stipend/minimum_cgpa/batch/application_deadline/job_description/apply_url/eligible_branches/selection_process/skills_required are falsy (`_is_blank_job`, backfill_blank_jobs.py:6), then re-runs `EmailProcessor.process(job.email_id)` for each. One-off data-repair script (imports `app.services.email_processor.EmailProcessor`, outside scope).

### 5. Config & Logging

- **config.py** — plain class, **not pydantic-settings**. `load_dotenv()` then `Settings` with `APP_NAME="Placement Copilot"`, `VERSION="1.0"`, and `DATABASE_URL = os.getenv("DATABASE_URL")` (config.py:9) — read once at import into module singleton `settings`. **No validation/default**: if the env var is missing, `settings.DATABASE_URL` is `None` and `create_engine(None)` fails at import time.
- **logging.py** — `configure_logging()` (logging.py:4): if the root logger already has handlers, returns immediately; otherwise `basicConfig(level=INFO, format="%(asctime)s %(levelname)s [%(name)s] %(message)s")`. Called once in `main.py:30` at import.

---

### Ranked Findings (production impact)

1. **Alembic migrations are non-functional and unused — schema exists only via `create_all` at startup** (alembic/env.py:21 `target_metadata=None`; empty `versions/`; alembic.ini:89 placeholder URL). Demonstrable: running `alembic upgrade head` cannot work (no target metadata, no revision files, wrong URL). Impact: **no versioned/migratable schema**; any schema change to a populated DB will not be applied — create_all only creates *new* tables and never alters existing ones. On an existing deployed DB, adding a column/model changes nothing unless tables are dropped. This is the highest-severity data-layer issue: a real operational failure path for schema evolution, not merely debt.

2. **ATS analysis data `strengths` and `weaknesses` are silently dropped** — `ATSMatchResult` (ats_match.py:57, 62) produces them, but neither `ATSMatch` model nor `ATSMatchResponse` has those columns/fields, and `ATSMatchRepository.create_match`/`upsert_match` (ats_match.py:17-34, 72-88) never persist them. Groq's strengths/weaknesses output is discarded with no error. Demonstrable data loss of generated analysis; the API response is consistent (also omits them) so it's not a crash, but the LLM's per-skill reasoning is unrecoverable.

3. **No uniqueness protection on writes that carry UNIQUE constraints** — `JobRepository.create` (job_repository.py:23-37) inserts against `email_id UNIQUE` with no IntegrityError guard, and `ATSMatchRepository.upsert_match` (ats_match.py:62-93) does query-then-insert against the `(resume_id, job_id)` UniqueConstraint with no IntegrityError handling. Under concurrent/repeated processing both can raise an unhandled `IntegrityError`. (Contrast: `EmailRepository.create` does guard with rollback+dedupe.) Impact is a real but concurrency-dependent failure.

4. **`save_parsed_resume` writes a naive timestamp into a timezone-aware column** — resume_repository.py:157 uses `datetime.utcnow()` (naive) for `resume.last_parsed_at` which is `DateTime(timezone=True)` (resume.py:65). Minor data-correctness/timezone inconsistency (naive UTC stored against a tz-aware column), and `datetime.utcnow()` is deprecated.

5. **Empty placeholder repository file** — `app/repositories/save_parsed_resume.py` contains one blank line and nothing else (the actual method lives in `ResumeRepository.save_parsed_resume`). Dead file; a future import would silently get nothing.

6. **Config fragility** — config.py:9 reads `DATABASE_URL` via plain `os.getenv` with no default/validation (and the class isn't pydantic-settings); a missing env var yields `None` and crashes `create_engine` at import with a confusing error.

7. **No data seeding** — init_db.py only creates schema; there is no seed/bootstrapping, so a fresh DB starts fully empty.

### Recommendation
For deep understanding: treat **startup `create_all`** (main.py:58 → init_db.py:13) as the *only* active schema mechanism; ignore Alembic for runtime behavior. To act: either (a) properly wire Alembic (`target_metadata=Base.metadata`, real URL from settings, generate an initial revision) for versioned migrations, or (b) drop Alembic entirely. Add `strengths`/`weaknesses` columns + response fields if that ATS data is wanted, add IntegrityError guards to `JobRepository.create`/`ATSMatchRepository.upsert_match`, and replace `datetime.utcnow()` with tz-aware `datetime.now(timezone.utc)`.

### Not covered / Uncertain
- Did not read the service layer that *drives* these repositories (`app/services/email_processor.py`, `service_container.py`, ATS service), so I could not confirm exact call sites/ordering of the write methods or whether `JobRepository.create`'s IntegrityError path is actually reachable in practice — severity on finding #3 is inferred from the constraints + lack of guards, not from a live trace.
- Did not read `app/api/*` routers to confirm every schema's request/response wiring; schema roles labeled from their field shapes and `from_attributes` flags.
- `app/scheduler/email_scheduler.py` (imported in main.py) not read — out of the named data-layer scope.

---
[Exploration: Explore (deepseek-v4-flash) | 64455ms | 6 turns | 14 tools | 26959in/7599out tokens | status: completed]
</HYDRATION_REPORT>

CRITICAL: Write your final answer DIRECTLY from the findings above. Do NOT re-page files the sub-agent already covered (no whole-file skeleton/symbols/read on those paths). To confirm one specific cited line, a narrow sb_read_code range (<=40 lines) is allowed. Files the report did NOT cover stay fully readable — locate them with superbrain_listDirectory / superbrain_search instead of guessing.

---
**Explore coverage (harness):** opened 2 file(s) over 6 turn(s). listed but not opened: app/models, app/schemas, app/repositories, app/database, app/core, alembic/versions, +2 more. Treat any subsystem this report does not explicitly cover as UNVERIFIED, not absent - confirm with a direct read or say what you could not verify.
