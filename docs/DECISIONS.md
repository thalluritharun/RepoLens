# Accepted decisions

- Name: RepoLens; path: C:/Users/steel/OneDrive/Desktop/Documents/RepoLens.
- Local rule-based MVP first; cloud deployment follows.
- Anonymous browser sessions and private history; no accounts initially.
- Conservative score with unknown checks, coverage, and possible score range.
- Next.js/TypeScript/Tailwind, Python/FastAPI, PostgreSQL, Redis/RQ, Docker.
- Weights: documentation 20, environment 20, execution 20, data 15, verification 15,
  traceability 10. Provisional label below 80% coverage.
- No scanned code execution, dependency installation, repository writes, or external data fetches.
- AI explanations and comparable-commit reports follow validation of the core engine.
- Learning sequence: engine, acquisition, API/jobs, UI, containers, operations.

The original feature list and analysis remain unchanged. README and docs/STATUS.md describe
what actually exists, superseding planning-only status statements in the original analysis.

## Updated scope (2026-11-24)

The user expanded scanning to every repository language/type. Retain public GitHub/read-only
access; remove Python eligibility gating. Use universal baseline checks, bounded ecosystem
parsers, repository-wide metadata including nested projects, and explicit unknown fallback.
The detailed methodology and UTF-8 regression checks are part of the maintained application.
Graphify maps the development codebase and docs; it is not silently inserted into the hosted worker.
