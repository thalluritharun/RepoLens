# Implementation status ? 2026-11-24

## Implemented locally

- Standalone deterministic Python engine: 18 weighted rules, conservative score, inspection
  coverage, unknown/inapplicable states, evidence, and JSON/Markdown exports.
- Offline demo/local-directory CLI and public GitHub acquisition pinned to a commit.
- FastAPI, PostgreSQL, Redis/RQ worker, recovery/retention process, and Docker Compose.
- Anonymous session ownership, private history, deletion, 30-day retention, and initial
  submission limits. Web binds to localhost; internal services are not published.
- Next.js/TypeScript/Tailwind dashboard with progress, score/category views, filters,
  evidence, exports, responsive layout, setup instructions, and learning exercises.

## Verification

- Production frontend build and TypeScript checks passed on Windows and Linux Docker.
- All 37 backend tests passed on Windows and in the final Linux API container, including
  lost-job requeue and retry exhaustion. Final HTTP health check returned 200/ok.
- Four Chromium browser tests passed against Docker: submission/progress, evidence,
  safe rendering, filters, export, deletion, error feedback, methodology, and mobile layout.
- Desktop and mobile screenshots inspected; screenshots are in frontend/test-results.
- All six Docker services started. PostgreSQL, Redis, and API health checks passed.
- A live pypa/sampleproject scan resolved commit 621e4974ca25ce531773def586ba3ed8e736b3fc,
  inspected three selected files, evaluated 18 checks, and returned a partial report:
  score 32/100, coverage 85%. These are heuristic signals, not a project quality verdict.
- The live smoke check confirmed export agreement, separate-session denial, and deletion.
  Its test scan was removed afterward.
- The offline demo scores 85 before its deliberately unpinned pandas entry is fixed.

## Remaining before public release

The local application is usable; the full cloud-release plan is not finished.
Calibrate rules against at least ten manually reviewed Python research repositories and
record per-rule false positives/negatives. No validated accuracy claim is made yet.

Public hosting needs a selected host, HTTPS, secure cookies, a trusted proxy/IP policy,
capacity/abuse validation, scheduled backups with a demonstrated restore, and monitoring.
Database creation uses SQLAlchemy create_all; introduce versioned migrations before
changing a populated production schema.

AI enrichment, provider verification/credential lifecycle, commit comparisons, and report
caching remain future milestones. The first release intentionally needs no AI key.

Starlette emits a non-blocking test-client deprecation warning recommending httpx2. Current
httpx tests pass; production GitHub acquisition is independently tested.

Git was initialized but detects that the folder is owned by the sandbox account. No commit
was made. Changing global safe.directory requires explicit user approval and was not applied.


## Version 0.2 / all-repository update

The user expanded eligibility beyond Python. All public GitHub repository languages/types now
reach the scanner. New reports use engine 0.2.0 and multi-ecosystem-v2, include an inferred
repository profile, recognize nested manifests, and distinguish parsed dependency formats
from recognized-only and generic fallback cases. No language rejection remains. Unsupported
or dynamic declarations stay unknown; a static documentation-only profile can exclude
executable-code checks only with complete inventory and readable selected docs.

The encoding bug was in persisted UI strings: UTF-8 punctuation had been interpreted as
Windows-1252. Known corrupted literals were repaired, UI punctuation is now ASCII-safe,
all edits use explicit UTF-8, and .editorconfig plus source/rendered-text regressions were added.
Historical user reports and their scores were preserved.

Methodology is now a detailed, keyboard-accessible, scrollable dialog backed by the actual
versioned API rule catalog. It covers the pipeline, all 18 weights/criteria, four statuses,
formulas/examples, ecosystem levels, applicability, evidence, limitations, and acquisition caps.

Validation for this update:
- 89 backend tests pass on Windows, including language/parser profiles, nested projects,
  unsupported syntax, non-Python GitHub acquisition, filename variants, and encoding.
- Six Chromium tests pass: existing audit flow plus null-score/history text and methodology
  interaction, focus containment, Escape dismissal, and mobile layout.
- Production builds and TypeScript checks pass; desktop/mobile methodology and history
  screenshots were inspected with no corrupted UI punctuation.
- Live octocat/Spoon-Knife (HTML/CSS) and sindresorhus/is (JavaScript/TypeScript) audits completed
  as partial reports with 18 checks. Exports matched reports; a second session was denied;
  the test scans were deleted. Partial/unknown results are explicit, not evidence that
  an ecosystem's build or dependency resolution was executed.
- Existing cloud-release, AI, comparison, and corpus-calibration milestones remain deferred.

Graphify outputs in graphify-out map this development codebase and its documentation.
The graph report records provenance, extraction gaps, health warnings, and token accounting.
It is not a runtime dependency for auditing public repositories.
