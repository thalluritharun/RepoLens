# RepoLens

A local-first reproducibility-readiness auditor for public GitHub repositories of any language or type.
It inspects source files without installing dependencies or executing repository code.
The product name is **RepoLens**; the preserved original feature list uses ReproLens.

## Start the app

Keep Docker Desktop running, open PowerShell in this folder, then run:

```powershell
docker compose up --build -d
```

Open **http://localhost:3000**. The API reference is at http://localhost:3000/api/docs.
Enter any public GitHub repository root URL, wait for the scan, inspect findings, and export JSON or Markdown.
No AI key is needed. Partial reports remain useful: read coverage and unknown checks.

```powershell
docker compose ps
docker compose logs --tail=80 worker
docker compose stop
docker compose start
```

`stop` preserves containers and data. Named Docker volumes hold PostgreSQL and Redis data.
Do not use `docker compose down -v` unless you intend to erase local scan history.
The web port binds only to localhost. Database, queue, and API ports are internal.

## Learn the engine without Docker

The project-local virtual environment has been prepared. To recreate it:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

Run from the backend folder:

```powershell
cd backend
..\.venv\Scripts\python.exe -m repolens.cli --demo --format markdown
..\.venv\Scripts\python.exe -m pytest -q
```

`--demo` uses synthetic files and makes no network calls. `--path PATH` inspects local files;
`--url https://github.com/owner/repository` fetches a real public repository.
The demo deliberately leaves pandas unpinned. Change that entry in `repolens/cli.py`
to an exact version, rerun, and inspect ENV02 and ENV03. This is your first exercise.
Local/demo reports have no GitHub evidence links and explicitly identify this limitation.

## Architecture

Browser -> Next.js same-origin proxy -> FastAPI -> PostgreSQL scan record -> Redis/RQ queue
-> Python worker -> GitHub snapshot -> deterministic rules -> stored report -> browser.

- `backend/repolens/engine.py`: pure analysis, 18 rules, evidence, conservative scoring.
- `backend/repolens/github.py`: validated URLs, commit-pinned source acquisition, byte/time limits.
- `backend/repolens/api.py`: anonymous sessions, access control, submissions, exports, deletion.
- `backend/repolens/jobs.py`: job execution and guarded state changes.
- `backend/repolens/maintenance.py`: recovery, stale-job handling, 30-day retention.
- `frontend/app/`: responsive Next.js dashboard and styling.

Read [the learning guide](docs/LEARNING.md), [the methodology](docs/METHODOLOGY.md), and
[implementation status](docs/STATUS.md) before extending the product.

## Configuration

Defaults work locally without an `.env` file. The scanner resolves the public Git HEAD and downloads a commit-pinned source archive. Archives over 24 MiB or 100,000 entries use a bounded REST fallback. To raise the fallback REST quota, copy `.env.example` to `.env`, set an optional read-only `GITHUB_TOKEN`, and recreate the backend:

```powershell
Copy-Item .env.example .env
# Edit .env locally; never paste your token into chat or commit it.
docker compose up -d --force-recreate api worker maintenance
```

The token is server-side only. Repository redirects are rejected; submit the new URL instead.
Sessions use HttpOnly SameSite=Strict cookies, hashed ownership keys, and 30-day expiration.
History is limited to the current browser's cookie. Losing the cookie loses access.

## Verification

```powershell
docker compose exec api python -m pytest -q
cd frontend
npm.cmd run build
npx.cmd playwright test
```

Browser tests expect the app on localhost:3000. Their deterministic fixture reports are mocked
in the test browser only; the app itself contains no pretend reports or fabricated scan history.
The separate live integration script exercises Docker services and real GitHub acquisition:

```powershell
# Run from the project root
.\.venv\Scripts\python.exe scripts\smoke.py
```

Dependencies are locked in `backend/requirements.txt` and `frontend/package-lock.json`.

## Limits and next milestones

This is a developmental readiness heuristic, not scientific reproducibility certification.
Auditing accepts software, scripts, static sites, datasets, documentation, and mixed repositories.
The universal baseline checks documentation and traceability. Ecosystem-specific checks recognize
nested manifests and parse bounded static declarations for Python, JavaScript/TypeScript, Rust,
Go, PHP, Dart/Flutter, Maven, and .NET. Other recognized or unknown formats use explicit unknown
results instead of Python-specific failures. See the methodology for exact coverage.
Documentation/assets-only profiles require complete inventory and readable selected docs;
checks that require executable code are then marked inapplicable. Unsupported/dynamic syntax,
ambiguous workspace lock coverage, and incomplete acquisition remain unknown.

AI explanations, commit comparisons, report caching, accounts, and cloud hosting are future work.
Before public deployment, complete corpus calibration, HTTPS/secure cookies, deployment-specific
proxy/IP controls, queue abuse testing, monitoring, and a verified database backup/restore.
See docs/STATUS.md for the actual validation completed in this checkout.

## Version 0.2 changes

The Python-only input restriction is removed. New reports include an inferred repository profile
and use policy `multi-ecosystem-v2`. Historical reports retain their original score and policy;
run a new scan for updated analysis. The detailed in-app methodology loads the actual backend
rule catalog. UI strings are stored as UTF-8, with encoding regression tests and `.editorconfig`.

## Graphify knowledge map

`graphify-out/graph.html`, `graphify-out/graph.json`, and `graphify-out/GRAPH_REPORT.md` map this
application's code and documentation. They are development artifacts, not a runtime scan
dependency. The report records extraction provenance, graph-health warnings, and token-accounting
limitations. `scripts/build_graph.py` prepares/rebuilds the graph using the installed graphifyy
interpreter; changed documentation requires fresh semantic extraction before a full rebuild.
Generated graph outputs are currently visible to Git unless explicitly ignored or selected for
commit. No scanned repository is modified and no GitHub write permission is requested.


## AI review

An optional review adds short explanations and next steps to failed and unknown
checks. It uses saved audit findings and evidence paths and preserves the original
scores. Clicking Generate AI review sends those details to OpenAI. Successful
reviews are saved with the report and included in JSON exports.

Set OPENAI_API_KEY in the local .env file to enable the feature. You can also set
REPOLENS_AI_MODEL. Recreate the API with docker compose up -d api after changing
the configuration. Rule-based audits and their explanations work with no key.


### Installation guides and report library

New AI-assisted scans include a guide built from bounded README/setup excerpts
and manifest paths in the scanned commit. Each documented step points to its
source. Command blocks are copied from recognized command lines; missing setup
details appear under "Before you start, confirm". The guide is saved in the
JSON report and Markdown export. Existing saved reviews can be rescanned to
produce a guide. Rule-based scans do not call a model.

The workspace adapts the Watermelon Library Dashboard registry item
(https://registry.watermelon.sh/r/library-dashboard.json). Its collection donut
and circulation chart are used for real check outcomes and recent audit scores.
The report library is searchable by repository name.
