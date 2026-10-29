# ContextForge Skill Studio

Turn team procedures into portable agent skills, with source evidence, immutable versions, scenario comparisons, and source-change review.

## Features

- Paste sources, upload TXT/Markdown/PDF/DOCX/PPTX files, or import existing documents. Original text and tables are preserved.
- Generate skills with Ollama, or receive an explicitly labeled extractive draft when the model is unavailable or produces invalid evidence.
- Edit Markdown procedures and review rules beside exact source quotations.
- Edit source documents to see affected rules and previous/current policy text. Regeneration creates a new draft; approval and export are blocked while sources are stale.
- Save scenarios and compare actual model responses with and without a skill. Review both outputs and required/forbidden phrase checks.
- Export a ZIP containing SKILL.md, original source references, scenarios, and provenance.
- Load a persistent example SSO support workspace. Sample data never fabricates model test results.

## Start locally

Requires Python 3.11+ and Node.js 20.9+. In PowerShell, from the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-studio.txt
Copy-Item .env.example backend/.env
```

Backend terminal:

```powershell
cd backend
..\.venv\Scripts\python.exe run.py
```

Frontend terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open http://localhost:3000, register a local account, and choose **Load example workspace** or **New skill**.

If ports 3000/8000 are occupied:

```powershell
# Backend terminal, from backend/
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8100

# Frontend terminal, from frontend/
$env:API_INTERNAL_URL='http://127.0.0.1:8100'
npm run dev -- --port 3100
```

The frontend proxies /api to API_INTERNAL_URL (default http://127.0.0.1:8000). NEXT_PUBLIC_API_URL is optional for a browser-accessible API on a separate origin. Configure these values at build time for production builds.

## Generation and testing

Install Ollama and pull the configured model with `ollama pull llama3.2`. Configure OLLAMA_BASE_URL, OLLAMA_MODEL, and OLLAMA_TIMEOUT in backend/.env.

Storage, editing, source review, sample data, and export work without Ollama. Generation falls back to a clearly labeled extractive draft. Scenario testing requires a working model and returns an error without recording a run if the model fails. Each scenario makes two model calls.

Phrase checks measure lexical compliance, not semantic correctness. Expected behavior is a human review rubric, not an automatically scored assertion. Review test criteria and both outputs. Approval records owner review, not a correctness certification.

## Try a source change

1. Load the example workspace and inspect **Evidence**.
2. Open **Manage sources** and change the escalation policy from 15 to 10 minutes.
3. Review the linked skill's change notice and affected rules.
4. **Regenerate draft**, review instructions, and adjust scenario expectations.
5. Save, run scenarios, review the outputs, approve, and export.

Regeneration retains scenarios for review. Runs belong to the exact skill version; saving or approving a newer version does not carry over a misleading current result. Prior versions remain in **History**.

Importing a document copies its text into a studio source. Edits elsewhere do not automatically synchronize; edit the studio source to review updated policy. This MVP tracks its own linked sources rather than external accounts.

## Export

```text
resolve-sso-login-failures/
  SKILL.md
  references/source-1.md
  references/source-2.md
  evals/scenarios.json
  provenance.json
```

SKILL.md contains standard name/description YAML frontmatter, procedures, and reference links. Provenance captures status, original source snapshots, and rule links. Scenario JSON is a ContextForge test definition, not a universal runner format. External actions need tools supplied by the target agent environment.

## Backend

FastAPI exposes /api/v1 and /v1. Interactive API documentation: http://localhost:8000/docs.

The /skills routes support list/create, edit, refresh, approve, test, versions, and ZIP export. /skills/sources supports list/create/edit, upload, and import. POST /skills/demo creates the example workspace.

SQLite stores users, sources, skills, revisions, and runs. Routes require authentication and enforce ownership. Version-aware writes reject stale edits with HTTP 409. New tables are created automatically on startup.

## Optional document research

Original chat, semantic/hybrid search, document management, and analytics remain in the app. ENABLE_RAG defaults to false so the studio starts without Qdrant or embedding downloads. Set ENABLE_RAG=true and install the full backend dependencies to initialize the original vector pipeline.

Docker Compose includes Qdrant, backend, frontend, and Nginx, with Ollama expected on the host. Copy .env.example to .env in the repository root, configure it, then run `docker compose up --build -d`. Change example secrets before hosting outside your machine.

## Verify

```powershell
# Repository root
.\.venv\Scripts\python.exe -m pip install pytest pytest-asyncio
cd backend
..\.venv\Scripts\python.exe -m pytest tests -q

# From frontend/
npm run lint
npx tsc --noEmit
npm run build
```

Integration tests cover ownership, version conflicts, evidence validation, original source preservation, drift, approval/history, ZIP contents, model comparisons, and unavailable-model errors. Model calls are mocked in tests.
