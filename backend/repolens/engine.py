"""Pure, deterministic readiness analysis. Never imports or executes scanned code."""
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from urllib.parse import quote
import re
from .ecosystems import is_doc, in_scope, profile, parse_manifest, LOCKS, test_artifact, resolved_entry

ENGINE_VERSION = '0.2.0'
POLICY_VERSION = 'multi-ecosystem-v2'

@dataclass
class Snapshot:
    repository: str
    commit: str
    paths: list[str]
    files: dict[str, str]
    blobs: dict[str, str] = field(default_factory=dict)
    skipped: dict[str, str] = field(default_factory=dict)
    tree_complete: bool = True

# id, category, weight, label, recommendation
RULES = [
 ('DOC01','Documentation',4,'README present','Add a nonempty README at the project root.'),
 ('DOC02','Documentation',6,'Project purpose documented','Describe the project goal in an Overview, About, or Purpose section.'),
 ('DOC03','Documentation',10,'Installation documented','Document installation and setup steps.'),
 ('ENV01','Environment',5,'Dependency manifest present','Declare dependencies or build setup using the manifest appropriate to the project ecosystem.'),
 ('ENV02','Environment',7,'Dependency versions constrained','Declare tested version constraints for every supported dependency entry.'),
 ('ENV03','Environment',8,'Resolution artifacts or pinned environment','Include a package lockfile, resolution record, or exact dependency pins for each detected project; verify freshness separately.'),
 ('RUN01','Execution',8,'Execution command documented','Document the build, run, preview, or usage command appropriate to this project.'),
 ('RUN02','Execution',6,'Entry point resolves','Document a script, declared package task, or native build target present in the repository.'),
 ('RUN03','Execution',6,'Expected output documented','Describe expected output, generated files, or sample output.'),
 ('DATA01','Data provenance',5,'Dataset source documented','Document a dataset source URL, DOI, or dataset identifier.'),
 ('DATA02','Data provenance',5,'Data acquisition documented','Explain how to download, obtain, or generate the dataset.'),
 ('DATA03','Data provenance',5,'Data preparation documented','Explain dataset preparation, preprocessing, or splitting.'),
 ('TEST01','Verification',5,'Test artifacts present','Include test or spec artifacts appropriate to the project ecosystem.'),
 ('TEST02','Verification',5,'Validation command documented','Document the command used to test, validate, or evaluate this project.'),
 ('TEST03','Verification',5,'Expected results documented','Document a baseline, expected metric, tolerance, or acceptance criterion.'),
 ('TRACE01','Traceability',4,'License information present','Include a nonempty LICENSE or COPYING file.'),
 ('TRACE02','Traceability',3,'Attribution or citation documented','Add citation metadata, author/contributor attribution, or maintainer information.'),
 ('TRACE03','Traceability',3,'Version history documented','Include a changelog, release notes, or documented version.'),
]

def score(results):
    applicable = sum(r['weight'] for r in results if r['status'] != 'NOT_APPLICABLE')
    passed = sum(r['weight'] for r in results if r['status'] == 'PASS')
    unknown = sum(r['weight'] for r in results if r['status'] == 'UNKNOWN')
    if not applicable:
        return dict(score=None, coverage=None, possible_max=None, provisional=True)
    return dict(score=round(100*passed/applicable,1), coverage=round(100*(applicable-unknown)/applicable,1),
                possible_max=round(100*(passed+unknown)/applicable,1), provisional=(applicable-unknown)/applicable < .8)

def analyze(snapshot: Snapshot):
    s = snapshot
    paths = sorted(p for p in s.paths if in_scope(p))
    project = profile(paths, s.tree_complete)
    docs = [p for p in paths if is_doc(p)]
    manifests = project['manifests']
    build_files = [path for path in paths if PurePosixPath(path).name.lower() in {'makefile','justfile','dockerfile','compose.yaml','compose.yml','docker-compose.yml','docker-compose.yaml'}]
    results = []

    def evidence(path, line=1):
        content = s.files.get(path,'').splitlines()
        return {'path':path,'line':line if content else None,'excerpt':content[line-1][:300] if content and line<=len(content) else '',
                'blob':s.blobs.get(path),'url':f'https://github.com/{s.repository}/blob/{s.commit}/{quote(path, safe="/")}'+(f'#L{line}' if content else '')}

    def absent(candidates):
        return 'UNKNOWN' if not s.tree_complete or any(p not in s.files for p in candidates) else 'FAIL'

    def presence(candidates, content_required=True):
        found = next((p for p in candidates if not content_required or s.files.get(p,'').strip()),None)
        return ('PASS',[evidence(found)],'File presence is a static signal; its behavior was not verified.') if found else (absent(candidates),[],'No matching nonempty file in the inspected scope.')

    def text(pattern):
        for path in docs:
            for i,line in enumerate(s.files.get(path,'').splitlines(),1):
                if re.search(pattern,line,re.I):
                    return 'PASS',[evidence(path,i)],'A documented text pattern matched; semantic correctness was not verified.'
        return absent(docs),[],'No supported pattern found in the inspected repository documentation.'


    no_data_pattern=r'\b(?:no external (?:data|datasets?) (?:is |are )?(?:required|needed|used)|does not (?:use|require) (?:external )?datasets?)\b'
    no_data_result=text(no_data_pattern)
    data_lines=[line for path in docs for line in s.files.get(path,'').splitlines() if not re.search(no_data_pattern,line,re.I)]
    data_signal=project['has_data_files'] or any(re.search(r'\b(dataset|datasets|training data|test data)\b',line,re.I) for line in data_lines)
    no_data=no_data_result[0]=='PASS'
    doc_only=project['kind']=='documentation' and all(path in s.files for path in docs)
    if project['kind']=='documentation' and not doc_only: project['kind']='generic'
    no_deps=text(r'\b(no (?:external |third.party )?dependencies|standard library only)\b')
    parsed=[parse_manifest(path,s.files[path]) if path in s.files else
            dict(path=path,ecosystem=profile([path])['ecosystems'][0],entries=[],unknown=True,reason='File was not inspected.',tasks={}) for path in manifests]
    project['dependency_parsers']=[{'path':p['path'],'ecosystem':p['ecosystem'],'complete':not p['unknown'],'note':p['reason']} for p in parsed]

    def environment(rule_id):
        if doc_only:
            return 'NOT_APPLICABLE',[],'Complete inventory contains documentation/assets only; no executable project or dependency manifest was detected.'
        if not manifests and no_deps[0]=='PASS':
            return 'NOT_APPLICABLE',no_deps[1],'Documentation explicitly declares no external dependencies; no contradictory manifest was found.'
        if rule_id=='ENV01':
            if not manifests and not build_files and project['ecosystems'] in (['Generic'],['Web/static'],['Shell'],['PowerShell']):
                return 'UNKNOWN',[],'No recognized dependency format; this project may not need a package manifest.'
            return presence(manifests+build_files)
        if not manifests:
            return 'UNKNOWN',[],'No recognized manifest to evaluate. Missing-manifest evidence is handled separately by ENV01.'
        if not s.tree_complete:
            return 'UNKNOWN',[],'Repository inventory is incomplete; dependencies from unlisted projects cannot be evaluated.'
        entries=[(item,entry) for item in parsed for entry in item['entries']]
        if rule_id=='ENV02':
            if any(item['unknown'] for item in parsed):
                return 'UNKNOWN',[],'One or more manifests are unavailable, dynamic, malformed, or use unsupported syntax; see repository profile.'
            if not entries:
                return 'NOT_APPLICABLE',[evidence(manifests[0])],'Supported manifests declare no external package dependencies.'
            bad=[(item,entry) for item,entry in entries if not entry[1]]
            return ('FAIL' if bad else 'PASS'),[evidence(item['path'],entry[3]) for item,entry in (bad or entries[:1])[:5]],'Static version constraints inspected across all recognized manifests; dependency resolution was not attempted.'
        groups={}
        for item in parsed:groups.setdefault((str(PurePosixPath(item['path']).parent),item['ecosystem']),[]).append(item)
        outcomes=[]
        for (folder,eco),items in groups.items():
            locks=[path for path in paths if str(PurePosixPath(path).parent)==folder and PurePosixPath(path).name.lower() in LOCKS.get(eco,set())]
            locked=[path for path in locks if s.files.get(path,'').strip()]
            group_entries=[entry for item in items for entry in item['entries']]
            uncertain=any(item['unknown'] for item in items)
            if locked:outcomes.append(('PASS',[evidence(locked[0])],'Resolution artifact detected; consistency with manifests was not verified.'))
            elif not uncertain and group_entries and all(entry[2] for entry in group_entries):
                outcomes.append(('PASS',[evidence(items[0]['path'])],'All evaluated direct dependencies are exactly pinned; transitive completeness is not verified.'))
            elif not uncertain and not group_entries:outcomes.append(('NOT_APPLICABLE',[],'No external dependencies declared.'))
            elif uncertain or any(path not in s.files for path in locks):outcomes.append(('UNKNOWN',[],'Cannot evaluate this project environment completely.'))
            elif any(PurePosixPath(path).name.lower() in LOCKS.get(eco,set()) and str(PurePosixPath(path).parent)!=folder for path in paths):
                outcomes.append(('UNKNOWN',[],'A lock exists elsewhere; workspace membership and lock coverage cannot be established statically.'))
            else:outcomes.append(('FAIL',[],'A detected project has no local resolution artifact and its direct dependencies are not all exactly pinned.'))
        if any(o[0]=='UNKNOWN' for o in outcomes):return 'UNKNOWN',[],'At least one project environment is unresolved or its workspace lock coverage is unclear.'
        failed=next((o for o in outcomes if o[0]=='FAIL'),None)
        if failed:return failed
        if all(o[0]=='NOT_APPLICABLE' for o in outcomes):return 'NOT_APPLICABLE',[],'All evaluated projects declare no external dependencies.'
        return 'PASS',[e for o in outcomes for e in o[1]][:5],'Every evaluated project has a resolution artifact or exact direct dependency pins; freshness and transitive completeness were not checked.'

    for rule_id, category, weight, label, recommendation in RULES:
        if rule_id=='DOC01':
            outcome = presence([p for p in paths if '/' not in p and PurePosixPath(p).stem.lower()=='readme'])
        elif rule_id=='DOC02': outcome = text(r'^\s*#+\s*(overview|about|purpose|introduction)\b|\b(this (project|repository|package|library) (is|provides|implements|aims))\b')
        elif rule_id=='DOC03': outcome = text(r'\b(pip install|uv sync|conda env create|npm (?:install|ci)|pnpm install|yarn install|bundle install|composer install|cargo build|go mod download|dotnet restore|flutter pub get|cmake)\b|^\s*#+\s*(installation|setup|getting started|usage|reading guide)\b')
        elif rule_id.startswith('ENV'): outcome = environment(rule_id)
        elif rule_id=='RUN01': outcome = text(r'\b(python3?\s+(?:-m\s+)?[\w./-]+|uv run\s+\S+|(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?[\w:-]+|(?:cargo|go|dotnet|swift|flutter|dart)\s+(?:run|build|test)|(?:node|ruby|php|Rscript|bash|sh|pwsh|perl|lua|julia)\s+\S+|(?:cmake|make|mvn|mvnw|gradle|gradlew|mix|sbt|docker|kubectl|terraform)\s+\S+|open\s+index\.html)')
        elif rule_id=='RUN02':
            matches=resolved_entry(paths,s.files,docs)
            outcome=('PASS',[evidence(path,line) for path,line in matches[:3]],'A documented command corresponds to an inventoried script, declared package task, or native build target; it was not executed.') if matches else (absent(docs+manifests),[],'No supported documented command could be linked to a repository script, task, or build target. Unsupported command forms may be missed.')
        elif rule_id=='RUN03': outcome = text(r'\b(expected output|sample output|outputs? (?:are|is) (?:saved|written)|generates? (?:a |the )?(?:file|plot|report))\b')
        elif rule_id.startswith('DATA'):
            if no_data and not data_signal: outcome = ('NOT_APPLICABLE',no_data_result[1],'Documentation explicitly states that no external data is required.')
            elif no_data: outcome = ('UNKNOWN',[],'Documentation includes both dataset references and a no-external-data statement; applicability needs review.')
            elif doc_only and not data_signal: outcome = ('NOT_APPLICABLE',[],'Documentation/assets-only profile with no external dataset signals.')
            elif not data_signal: outcome = ('UNKNOWN',[],'Dataset applicability is not established; absence of documentation is not proof of inapplicability.')
            else: outcome = text({'DATA01':r'(dataset.*(?:https?://|doi:|10\.\d{4,}/)|(?:https?://.*(?:zenodo|huggingface|kaggle|openml)))','DATA02':r'\b(download|obtain|generate|fetch)\b.*\b(data|dataset)\b','DATA03':r'\b(preprocess\w*|prepar\w*|split)\b.*\b(data|dataset)\b'}[rule_id])
        elif rule_id=='TEST01': outcome = presence([p for p in paths if test_artifact(p)],False)
        elif rule_id=='TEST02': outcome = text(r'\b(pytest|python3? -m unittest|python3? .*evaluat\w*\.py|(?:npm|pnpm|yarn|bun|cargo|go|dotnet|swift|flutter|dart) (?:run )?test|mvn (?:test|verify)|gradle test|bundle exec (?:rspec|rake)|mix test|ctest|make (?:test|check)|phpunit|R CMD check)\b')
        elif rule_id=='TEST03': outcome = text(r'\b(baseline|expected (?:accuracy|metric|results?)|tolerance|acceptance criteri[ao])\b')
        elif rule_id=='TRACE01': outcome = presence([p for p in paths if '/' not in p and re.match(r'^(licen[cs]e|copying)([._-]|$)',p,re.I)])
        elif rule_id=='TRACE02':
            outcome = presence([p for p in paths if PurePosixPath(p).name.lower() in {'citation.cff','authors','authors.md','contributors.md'}])
            if outcome[0]!='PASS':
                documented = text(r'^\s*#+\s*(citation|citing|authors?|contributors?|maintainers?)\b|@(?:article|inproceedings|software)\{')
                if documented[0]=='PASS' or outcome[0]!='UNKNOWN': outcome = documented
        else: outcome = text(r'^\s*#+.*\b(changelog|release notes|version\s+\d)\b')
        if doc_only and (rule_id.startswith('RUN') or rule_id.startswith('TEST')):
            outcome=('NOT_APPLICABLE',[],'Complete inventory contains documentation/assets only; executable-code checks do not apply. Documentation quality and traceability are still assessed.')
        status, ev, detail = outcome
        results.append(dict(rule_id=rule_id,category=category,weight=weight,title=label,status=status,
                            severity='High' if weight>=7 else 'Medium' if weight>=4 else 'Low',
                            confidence='Not assessed' if status=='UNKNOWN' else 'Moderate' if rule_id in {'DOC02','DOC03','RUN01','RUN03','DATA01','DATA02','DATA03','TEST02','TEST03','TRACE02','TRACE03'} else 'High',
                            confidence_reason=detail,evidence=ev,recommendation=('Criterion detected. Keep this evidence current as the project changes.' if status=='PASS' else 'No action required for this explicitly inapplicable check.' if status=='NOT_APPLICABLE' else recommendation),
                            searched_scope='Repository-wide documentation and recognized manifests, including nested projects; generated/vendor folders excluded; file/time limits apply.'))
    categories = {cat:score([r for r in results if r['category']==cat]) for cat in dict.fromkeys(r[1] for r in RULES)}
    return dict(schema_version='1',engine_version=ENGINE_VERSION,policy_version=POLICY_VERSION,repository=s.repository,
                commit=s.commit,profile=project,**score(results),categories=categories,results=results,
                manifest=dict(tree_complete=s.tree_complete,files_inspected=len(s.files),paths_discovered=len(paths),skipped=s.skipped),
                limitations=['Static readiness signals only: code, tests, installation, data access, and research results were not executed or verified.',
                             'All repository languages are accepted. Dependency parsing is bounded; unsupported formats are unknown. Documentation patterns can miss equivalent wording.',
                             'Weights and the 80% provisional threshold are product choices, not a validated scientific metric.'])
