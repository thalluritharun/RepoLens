"""Public, versioned explanation of the exact deterministic scoring catalog."""
from .engine import ENGINE_VERSION, POLICY_VERSION, RULES

DETAILS = {
 'DOC01':'A nonempty root README is present. Missing or unreadable candidates are distinguished.',
 'DOC02':'Documentation contains an Overview/About/Purpose/Introduction heading or an explicit project-purpose sentence.',
 'DOC03':'Documentation includes setup/installation/usage guidance or a recognized dependency-install/build command.',
 'ENV01':'At least one recognized dependency or build manifest is present and nonempty. Presence does not validate its contents.',
 'ENV02':'Every evaluable dependency in every detected manifest has a version constraint. Ranges earn credit; dynamic, unavailable, or unsupported declarations are unknown.',
 'ENV03':'Each detected project directory has a matching resolution artifact or exact direct-dependency pins. A lock in an unrelated directory does not cover another project. Ambiguous workspace coverage is unknown.',
 'RUN01':'Documentation contains a supported build, run, preview, or usage command. The command is never executed.',
 'RUN02':'A documented command corresponds to an inventoried script, a declared package task, or a recognized native build manifest. Unsupported command forms may be missed.',
 'RUN03':'Documentation describes expected/sample output, generated files, plots, or reports.',
 'DATA01':'When dataset usage is established, documentation identifies a dataset source URL, DOI, or recognized registry URL.',
 'DATA02':'When dataset usage is established, documentation explains acquisition or generation.',
 'DATA03':'When dataset usage is established, documentation explains preparation, preprocessing, or splitting.',
 'TEST01':'The repository inventory includes ecosystem-neutral test/spec naming or source files in test directories. This does not establish that tests pass.',
 'TEST02':'Documentation includes a supported validation command, such as npm test, cargo test, go test, dotnet test, pytest, or ctest.',
 'TEST03':'Documentation records an expected metric/result, baseline, tolerance, or acceptance criterion.',
 'TRACE01':'A nonempty root LICENSE or COPYING file is present. No legal license interpretation is performed.',
 'TRACE02':'Citation metadata, author/contributor files, or a citation/author/contributor/maintainer section is present.',
 'TRACE03':'Documentation contains a changelog, release-notes heading, or version heading.',
}

def methodology():
    categories={}
    for _,category,weight,_,_ in RULES:categories[category]=categories.get(category,0)+weight
    return {
        'engine_version':ENGINE_VERSION,'policy_version':POLICY_VERSION,'schema_version':'1',
        'categories':categories,
        'rules':[{'id':rid,'category':category,'weight':weight,'title':title,'criterion':DETAILS[rid],'recommendation':recommendation}
                 for rid,category,weight,title,recommendation in RULES],
        'states':[
            {'name':'PASS','meaning':'The stated evidence criterion was found. Its weight earns confirmed credit.'},
            {'name':'FAIL','meaning':'Inspection of the relevant scope supports a missing criterion. Its weight earns no credit.'},
            {'name':'UNKNOWN','meaning':'Evidence is unavailable, unsupported, ambiguous, or insufficient. No confirmed credit is earned; inspection coverage decreases.'},
            {'name':'NOT_APPLICABLE','meaning':'The rule does not apply under the documented profile or explicit evidence. Its weight is removed from the denominator.'}],
        'pipeline':[
            'Validate a public GitHub repository root URL, regardless of language or repository type.',
            'Resolve the default branch to one immutable commit and inventory its files.',
            'Detect ecosystem manifests, including nested projects, and inspect selected text from a commit-pinned public archive or the bounded REST fallback.',
            'Apply 18 deterministic criteria, attach evidence, and calculate readiness plus inspection coverage.',
            'Save a versioned report for this browser session and offer JSON/Markdown exports.'],
        'ecosystems':[
            {'level':'Bounded dependency parsing','names':'Python, JavaScript/TypeScript (package.json), Rust, Go, PHP, Dart/Flutter, Maven, .NET project files','detail':'Static declarations only. Conditional, inherited, remote, workspace, or dynamic dependencies may be unknown. No package manager is run.'},
            {'level':'Manifest recognition','names':'Ruby, Gradle, R, Swift, Julia, C/C++, Elixir, Haskell, Scala, Perl, Zig, Crystal, Erlang, Clojure and additional Python/JS formats','detail':'Manifest presence and matching resolution artifacts can be checked. Dependency-version parsing is explicitly unknown where unsupported.'},
            {'level':'Universal baseline','names':'All remaining languages, scripts, static sites, documentation, datasets, and mixed repositories','detail':'No language gate. Documentation, inventory, attribution, and evidence checks still run. Unrecognized dependency formats are not mistaken for missing Python requirements.'}],
        'applicability':[
            'Documentation/assets-only classification requires a complete inventory and readable selected documentation. Environment, execution, and executable-test checks are then inapplicable. This is a stated static profile, not proof about external resources.',
            'A dataset reference or data-file signal enables data checks. Explicit no-external-data wording can exclude them; conflicting evidence is unknown. Other software without dataset evidence keeps data applicability unknown.',
            'Supported manifests declaring no external dependencies exclude dependency-version and resolution checks. Explicit no-dependency documentation is accepted only when no contradictory manifest exists.',
            'Nested manifests are evaluated together. An unsupported manifest can make an aggregate environment check unknown. An unrelated lockfile never grants credit to every package.',
            'Unknown checks stay in the score denominator; they are never silently treated as passed or inapplicable.'],
        'limits':{'candidate_files':200,'per_file_kib':512,'total_mib':10,'acquisition_seconds':280,'worker_seconds':320,'history_days':30},
        'limitations':[
            'This score measures static readiness signals, not successful installation, test execution, dataset accessibility, or reproduction of research results.',
            'Documentation matching uses explicit patterns and can miss equivalent wording or reward superficial text. Confidence labels are qualitative detection judgments, not probabilities.',
            'Lockfiles and checksum/resolution records are recognized by nonempty presence. Freshness, integrity, transitive closure, and consistency with manifests are not verified. Go go.sum is a checksum record, not an exact lock.',
            'Rust bare versions and Go/NuGet minimum versions are constraints, not exact pins. Missing inherited versions, path dependencies, and workspace references can remain unknown.',
            'Public archives are capped at 24 MiB and 100,000 entries. Oversized archives use GitHub REST with up to 20 selected-file fetches. Archive rules can omit paths, and submodules are out of scope.',
            'Generated/vendor directories are excluded. Binary files, symlinks, submodules, and Git LFS targets are not followed. Size limits, timeouts, and truncated inventories are recorded.',
            'Weights and the 80% provisional threshold are product choices awaiting corpus calibration. Severity does not change weights. Overlapping evidence can support distinct criteria.',
            'Reports retain their original engine and policy versions. Old Python-only reports are not rescored automatically; submit a new scan to use this policy.'],
    }
