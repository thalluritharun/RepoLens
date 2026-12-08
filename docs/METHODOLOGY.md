# RepoLens methodology 0.2.0

Policy: `multi-ecosystem-v2`. This document reflects the catalog also exposed by `/api/methodology`.

## Purpose and scope

All public GitHub repository languages and types are accepted. Static inspection measures readiness signals; it does not prove that a project runs or results reproduce.

## Pipeline

1. Validate a public GitHub repository root URL, regardless of language or repository type.
2. Resolve the default branch to one immutable commit and inventory its files.
3. Detect ecosystem manifests, including nested projects, and inspect selected text from a commit-pinned public archive or the bounded REST fallback.
4. Apply 18 deterministic criteria, attach evidence, and calculate readiness plus inspection coverage.
5. Save a versioned report for this browser session and offer JSON/Markdown exports.

## Scoring

For applicable weight A, passed weight P, and unknown weight U: score = 100P/A; coverage = 100(A-U)/A; possible range = 100P/A to 100(P+U)/A. Unknown remains in the denominator. Only NOT_APPLICABLE weights are removed. A zero denominator is N/A. Coverage below 80% is provisional. Category scores use their own weights; the overall score is not an average of category percentages.

Example: 60 passed, 20 failed, 20 unknown gives score 60, coverage 80%, possible range 60 to 80. Severity does not change weights.

- **PASS**: The stated evidence criterion was found. Its weight earns confirmed credit.
- **FAIL**: Inspection of the relevant scope supports a missing criterion. Its weight earns no credit.
- **UNKNOWN**: Evidence is unavailable, unsupported, ambiguous, or insufficient. No confirmed credit is earned; inspection coverage decreases.
- **NOT_APPLICABLE**: The rule does not apply under the documented profile or explicit evidence. Its weight is removed from the denominator.

## Complete rule catalog

### Documentation (20 points)

- **DOC01 / README present / 4 points:** A nonempty root README is present. Missing or unreadable candidates are distinguished.
- **DOC02 / Project purpose documented / 6 points:** Documentation contains an Overview/About/Purpose/Introduction heading or an explicit project-purpose sentence.
- **DOC03 / Installation documented / 10 points:** Documentation includes setup/installation/usage guidance or a recognized dependency-install/build command.

### Environment (20 points)

- **ENV01 / Dependency manifest present / 5 points:** At least one recognized dependency or build manifest is present and nonempty. Presence does not validate its contents.
- **ENV02 / Dependency versions constrained / 7 points:** Every evaluable dependency in every detected manifest has a version constraint. Ranges earn credit; dynamic, unavailable, or unsupported declarations are unknown.
- **ENV03 / Resolution artifacts or pinned environment / 8 points:** Each detected project directory has a matching resolution artifact or exact direct-dependency pins. A lock in an unrelated directory does not cover another project. Ambiguous workspace coverage is unknown.

### Execution (20 points)

- **RUN01 / Execution command documented / 8 points:** Documentation contains a supported build, run, preview, or usage command. The command is never executed.
- **RUN02 / Entry point resolves / 6 points:** A documented command corresponds to an inventoried script, a declared package task, or a recognized native build manifest. Unsupported command forms may be missed.
- **RUN03 / Expected output documented / 6 points:** Documentation describes expected/sample output, generated files, plots, or reports.

### Data provenance (15 points)

- **DATA01 / Dataset source documented / 5 points:** When dataset usage is established, documentation identifies a dataset source URL, DOI, or recognized registry URL.
- **DATA02 / Data acquisition documented / 5 points:** When dataset usage is established, documentation explains acquisition or generation.
- **DATA03 / Data preparation documented / 5 points:** When dataset usage is established, documentation explains preparation, preprocessing, or splitting.

### Verification (15 points)

- **TEST01 / Test artifacts present / 5 points:** The repository inventory includes ecosystem-neutral test/spec naming or source files in test directories. This does not establish that tests pass.
- **TEST02 / Validation command documented / 5 points:** Documentation includes a supported validation command, such as npm test, cargo test, go test, dotnet test, pytest, or ctest.
- **TEST03 / Expected results documented / 5 points:** Documentation records an expected metric/result, baseline, tolerance, or acceptance criterion.

### Traceability (10 points)

- **TRACE01 / License information present / 4 points:** A nonempty root LICENSE or COPYING file is present. No legal license interpretation is performed.
- **TRACE02 / Attribution or citation documented / 3 points:** Citation metadata, author/contributor files, or a citation/author/contributor/maintainer section is present.
- **TRACE03 / Version history documented / 3 points:** Documentation contains a changelog, release-notes heading, or version heading.

## Ecosystem coverage

### Bounded dependency parsing

Python, JavaScript/TypeScript (package.json), Rust, Go, PHP, Dart/Flutter, Maven, .NET project files.

Static declarations only. Conditional, inherited, remote, workspace, or dynamic dependencies may be unknown. No package manager is run.

### Manifest recognition

Ruby, Gradle, R, Swift, Julia, C/C++, Elixir, Haskell, Scala, Perl, Zig, Crystal, Erlang, Clojure and additional Python/JS formats.

Manifest presence and matching resolution artifacts can be checked. Dependency-version parsing is explicitly unknown where unsupported.

### Universal baseline

All remaining languages, scripts, static sites, documentation, datasets, and mixed repositories.

No language gate. Documentation, inventory, attribution, and evidence checks still run. Unrecognized dependency formats are not mistaken for missing Python requirements.

## Applicability

- Documentation/assets-only classification requires a complete inventory and readable selected documentation. Environment, execution, and executable-test checks are then inapplicable. This is a stated static profile, not proof about external resources.
- A dataset reference or data-file signal enables data checks. Explicit no-external-data wording can exclude them; conflicting evidence is unknown. Other software without dataset evidence keeps data applicability unknown.
- Supported manifests declaring no external dependencies exclude dependency-version and resolution checks. Explicit no-dependency documentation is accepted only when no contradictory manifest exists.
- Nested manifests are evaluated together. An unsupported manifest can make an aggregate environment check unknown. An unrelated lockfile never grants credit to every package.
- Unknown checks stay in the score denominator; they are never silently treated as passed or inapplicable.

## Acquisition and evidence

200 selected candidates; 512 KiB per file; 10 MiB combined text; 280-second acquisition budget; 320-second worker deadline. Root metadata is prioritized, followed by nested manifests, then documentation. Generated/vendor directories are excluded. Unreadable, oversized, unsupported, and unvisited files remain visible as skipped/unknown. Repository code, builds, tests, dependencies, datasets, and external links are never executed or downloaded.

Evidence links identify the exact commit, path, and line when text was inspected. Missing requirements name the scope searched instead of fabricating lines. Confidence is a qualitative judgment of detection, not probability of reproduction.

## Limitations

- This score measures static readiness signals, not successful installation, test execution, dataset accessibility, or reproduction of research results.
- Documentation matching uses explicit patterns and can miss equivalent wording or reward superficial text. Confidence labels are qualitative detection judgments, not probabilities.
- Lockfiles and checksum/resolution records are recognized by nonempty presence. Freshness, integrity, transitive closure, and consistency with manifests are not verified. Go go.sum is a checksum record, not an exact lock.
- Rust bare versions and Go/NuGet minimum versions are constraints, not exact pins. Missing inherited versions, path dependencies, and workspace references can remain unknown.
- Generated/vendor directories are excluded. Binary files, symlinks, submodules, and Git LFS targets are not followed. Size limits, timeouts, and truncated inventories are recorded.
- Weights and the 80% provisional threshold are product choices awaiting corpus calibration. Severity does not change weights. Overlapping evidence can support distinct criteria.
- Reports retain their original engine and policy versions. Old Python-only reports are not rescored automatically; submit a new scan to use this policy.

## Parser references

- [npm package.json](https://docs.npmjs.com/cli/v11/configuring-npm/package-json/) documents dependency and script declarations.
- [Cargo version requirements](https://doc.rust-lang.org/cargo/reference/specifying-dependencies.html) explains why bare Rust versions are ranges.
- [Go module reference](https://go.dev/doc/modules/gomod-ref) describes minimum dependency versions.
- [NuGet PackageReference](https://learn.microsoft.com/en-us/nuget/consume-packages/package-references-in-project-files) explains version range semantics.

Public source archives have a 24 MiB download cap and a 100,000-entry limit. Oversized archives use a REST fallback with up to 20 selected-file fetches. Archive rules can omit paths, and submodules are out of scope.
