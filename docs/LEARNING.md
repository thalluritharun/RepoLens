# Learn RepoLens by following one scan

## 1. Start with a pure function

Open `backend/repolens/engine.py`. `analyze(snapshot)` takes files and returns a report.
No database, network, or browser is needed. This makes failures reproducible and tests fast.
Run `python -m repolens.cli --demo --format markdown` using the virtual environment as shown
in the README. Find ENV02: pandas deliberately has no version constraint.

Exercise: pin pandas in the demo. Predict the score change before running it again.
Then remove the pin and verify the score returns. Do not install the scanned dependencies.

## 2. Understand score versus confidence

A 60-point score with 80% coverage means 60 points are confirmed, 20 failed, and 20 remain
unknown. It does not mean an 80% probability of reproducing a paper. The possible score range
is 60 to 80. An unknown check is not silently removed from the denominator.

Exercise: read `test_unknown_not_silently_removed`. Change its unknown weight in a temporary
experiment and calculate the expected result manually. Restore the fixture when finished.

## 3. Follow a network boundary

Open `github.py`. The URL parser accepts a GitHub repository, not an arbitrary download URL.
The scanner resolves the default branch once, walks its Git tree, and fetches blobs by SHA.
That is why a branch changing during a scan cannot mix two versions of a README and manifest.

Exercise: inspect a finding's evidence link. Compare its commit segment with the report SHA.

## 4. Understand the six containers

- Web: renders React and proxies `/api` to the backend on the internal Docker network.
- API: validates submissions and owns browser sessions and report access.
- Worker: performs scans; a slow GitHub request does not block the website.
- PostgreSQL: stores scan records and finished reports durably.
- Redis: holds the queue and temporary rate-limit/lock state.
- Maintenance: retries lost submissions, expires stalled work, and deletes old reports.

Run `docker compose ps`, then submit a scan and run `docker compose logs --tail=80 worker`.
Recognize the scan ID in the logs and match it to the API response in browser developer tools.

## 5. Inspect API requests

Open browser developer tools, choose Network, and submit a repository. Look for:
POST `/api/scans` (accepted scan ID), repeated GET `/api/scans/{id}` (progress), then the report.
Open an incognito window: the first browser's history must not appear there.

Exercise: open `/api/docs` and inspect the API schema. Avoid repeated scans while learning;
anonymous GitHub requests are limited. No GitHub token is required for the offline exercises.

## 6. Change the interface safely

Use `cd frontend`, `npm.cmd run dev`, and open its printed URL for UI-only development.
For the live API proxy outside Docker, set `API_INTERNAL_URL` to a reachable backend; the
standard Docker workflow avoids needing to expose the API. Do not run the dev server on
port 3000 while the Docker web container owns that port.

For the complete application, edit the code and run `docker compose up --build -d`.
A Docker image packages the app and its runtime; a container is a running instance of that image.
A volume keeps database data even when the container is replaced.

## 7. Test before adding AI

Run the backend tests and browser tests from README. Read a failing assertion before changing
code. Add a new rule only after defining what would count as pass, fail, unknown, and evidence.
AI will later explain the results, but it will never control these statuses or their score.
