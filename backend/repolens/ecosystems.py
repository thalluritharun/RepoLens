"""Static ecosystem recognition and bounded dependency parsing. No build tools run."""
from pathlib import PurePosixPath
import json
import re
import tomllib
import xml.etree.ElementTree as ET
import yaml
from packaging.requirements import Requirement

MANIFESTS = {
    'requirements.txt': 'Python', 'pyproject.toml': 'Python', 'environment.yml': 'Python',
    'environment.yaml': 'Python', 'setup.py': 'Python', 'setup.cfg': 'Python', 'pipfile': 'Python',
    'package.json': 'JavaScript/TypeScript', 'deno.json': 'JavaScript/TypeScript',
    'deno.jsonc': 'JavaScript/TypeScript', 'cargo.toml': 'Rust', 'go.mod': 'Go',
    'pom.xml': 'Java/Kotlin', 'build.gradle': 'Java/Kotlin', 'build.gradle.kts': 'Java/Kotlin',
    'composer.json': 'PHP', 'gemfile': 'Ruby', 'pubspec.yaml': 'Dart/Flutter',
    'description': 'R', 'package.swift': 'Swift', 'mix.exs': 'Elixir', 'project.toml': 'Julia',
    'cmakelists.txt': 'C/C++', 'meson.build': 'C/C++', 'vcpkg.json': 'C/C++',
    'conanfile.py': 'C/C++', 'conanfile.txt': 'C/C++', 'build.sbt': 'Scala',
    'stack.yaml': 'Haskell', 'cabal.project': 'Haskell', 'cpanfile': 'Perl',
    'build.zig': 'Zig', 'shard.yml': 'Crystal', 'rebar.config': 'Erlang',
    'deps.edn': 'Clojure', 'project.clj': 'Clojure', 'packages.config': '.NET',
}
LOCKS = {
    'Python': {'uv.lock','poetry.lock','pipfile.lock','conda-lock.yml'},
    'JavaScript/TypeScript': {'package-lock.json','npm-shrinkwrap.json','yarn.lock','pnpm-lock.yaml','bun.lock','bun.lockb','deno.lock'},
    'Rust': {'cargo.lock'}, 'Go': {'go.sum'}, 'PHP': {'composer.lock'}, 'Ruby': {'gemfile.lock'},
    'Dart/Flutter': {'pubspec.lock'}, '.NET': {'packages.lock.json'}, 'Java/Kotlin': {'gradle.lockfile'},
    'R': {'renv.lock'}, 'Swift': {'package.resolved'}, 'Julia': {'manifest.toml'},
    'Elixir': {'mix.lock'}, 'C/C++': {'conan.lock'}, 'Haskell': {'stack.yaml.lock','cabal.project.freeze'},
    'Crystal': {'shard.lock'}, 'Erlang': {'rebar.lock'},
}
EXTENSIONS = {
    '.py':'Python','.ipynb':'Python','.js':'JavaScript/TypeScript','.jsx':'JavaScript/TypeScript',
    '.ts':'JavaScript/TypeScript','.tsx':'JavaScript/TypeScript','.mjs':'JavaScript/TypeScript',
    '.go':'Go','.rs':'Rust','.java':'Java/Kotlin','.kt':'Java/Kotlin','.php':'PHP','.rb':'Ruby',
    '.cs':'.NET','.fs':'.NET','.vb':'.NET','.r':'R','.swift':'Swift','.dart':'Dart/Flutter',
    '.c':'C/C++','.cpp':'C/C++','.h':'C/C++','.cc':'C/C++','.hpp':'C/C++','.jl':'Julia',
    '.ex':'Elixir','.exs':'Elixir','.hs':'Haskell','.scala':'Scala','.pl':'Perl','.lua':'Lua',
    '.sh':'Shell','.ps1':'PowerShell','.bat':'Shell','.html':'Web/static','.css':'Web/static',
    '.vue':'JavaScript/TypeScript','.svelte':'JavaScript/TypeScript','.tf':'Infrastructure',
    '.sql':'SQL','.zig':'Zig','.erl':'Erlang','.clj':'Clojure','.cr':'Crystal','.tex':'LaTeX',
}
IGNORED = {'node_modules','.git','.venv','venv','vendor','dist','build','target','.next','__pycache__'}
DATA_EXT = {'.csv','.tsv','.parquet','.arrow','.h5','.hdf5','.npy','.npz','.xlsx','.sqlite','.db'}
DOC_EXT = {'.md','.rst','.txt','.adoc','.pdf','.png','.jpg','.jpeg','.svg','.gif','.webp','.ico'}
ENV_TEMPLATES = {'.env.example', '.env.sample', '.env.template', '.env.dist', 'example.env', 'sample.env',
                 '.env.local.example', '.env.development.example'}
RUNTIME_FILES = {'.nvmrc': 'Node.js', '.node-version': 'Node.js', '.python-version': 'Python',
                 '.ruby-version': 'Ruby', '.java-version': 'Java'}
COMPOSE_FILES = ('compose.yaml', 'compose.yml', 'docker-compose.yaml', 'docker-compose.yml')

def in_scope(path):
    return not any(part.lower() in IGNORED for part in PurePosixPath(path).parts[:-1])

def ecosystem(path):
    p=PurePosixPath(path)
    if not in_scope(path): return None
    if p.suffix.lower() in {'.csproj','.fsproj','.vbproj'}: return '.NET'
    if p.suffix.lower()=='.cabal': return 'Haskell'
    return MANIFESTS.get(p.name.lower())

def is_manifest(path): return ecosystem(path) is not None

def is_lock(path):
    return in_scope(path) and PurePosixPath(path).name.lower() in set().union(*LOCKS.values())

def is_doc(path):
    p=PurePosixPath(path)
    return in_scope(path) and (p.suffix.lower() in {'.md','.rst','.adoc'} or
        p.name.lower() in {'readme','license','copying','authors','contributors','changelog'} or
        bool(re.match(r'^(?:licen[cs]e|copying)(?:[._-]|$)',p.name,re.I)) or
        p.suffix.lower()=='.txt' and not is_manifest(path))

def selected(path):
    name=PurePosixPath(path).name.lower()
    return in_scope(path) and (is_doc(path) or is_manifest(path) or is_lock(path) or name in
        {'citation.cff', 'makefile', 'justfile', 'dockerfile', *COMPOSE_FILES, *ENV_TEMPLATES, *RUNTIME_FILES})

def profile(paths, complete=True):
    paths=[p for p in paths if in_scope(p)]
    ecosystems=sorted({ecosystem(p) or EXTENSIONS.get(PurePosixPath(p).suffix.lower()) for p in paths} - {None})
    manifests=[p for p in paths if is_manifest(p)]
    data=any(PurePosixPath(p).suffix.lower() in DATA_EXT for p in paths)
    doc_only=bool(paths) and complete and not ecosystems and not data and all(
        is_doc(p) or PurePosixPath(p).suffix.lower() in DOC_EXT or
        PurePosixPath(p).name.lower() in {'.gitignore','.gitattributes','.editorconfig','citation.cff'} for p in paths)
    kind='documentation' if doc_only else 'data' if data and not ecosystems else 'software' if ecosystems else 'generic'
    return {'kind':kind,'ecosystems':ecosystems or ['Generic'], 'manifests':manifests,
            'analysis_scope':'Repository-wide static signals; bounded parsing of recognized manifests, including nested projects.',
            'has_data_files':data}

def parse_manifest(path, content):
    """Return (name, constraint?, exact?, line) entries and explicit parsing uncertainty."""
    result={'path':path,'ecosystem':ecosystem(path),'entries':[],'unknown':False,'reason':'','tasks':{}}
    name=PurePosixPath(path).name.lower()
    lines=content.splitlines()
    def add(dep,version,style='semver'):
        line=next((i for i,l in enumerate(lines,1) if str(dep) in l),1)
        if not isinstance(version,str):
            result['unknown']=True; return
        v=version.strip()
        if re.search(r'(?:https?://|git[+:]|file:|path:|workspace:|\$\{|\$\()',v):
            result['unknown']=True; return
        constrained=bool(re.search(r'\d',v)) and v.lower() not in {'*','latest','next','any'}
        exact=bool(re.fullmatch(r'=?v?\d+\.\d+(?:\.\d+)?(?:-[\w.-]+)?',v))
        if style=='cargo': exact=bool(re.fullmatch(r'=\d+\.\d+\.\d+(?:-[\w.-]+)?',v))
        if style=='minimum': exact=bool(re.fullmatch(r'\[\d+(?:\.\d+)+\]',v))
        result['entries'].append((str(dep),constrained,exact,line))
    def python_dep(entry):
        req=Requirement(entry)
        if req.url: result['unknown']=True; return
        line=next((i for i,l in enumerate(lines,1) if req.name in l),1)
        exact=any(s.operator in {'==','==='} and '*' not in s.version for s in req.specifier)
        result['entries'].append((req.name,bool(req.specifier),exact,line))
    try:
        if name=='requirements.txt':
            for line in lines:
                entry=re.split(r'\s+#',line.strip())[0]
                if entry and not entry.startswith('#'): python_dep(entry)
        elif name=='pyproject.toml':
            data=tomllib.loads(content); project=data.get('project',{})
            if 'dependencies' not in project or 'dependencies' in project.get('dynamic',[]):result['unknown']=True
            deps=project.get('dependencies',[])
            if not isinstance(deps,list):raise ValueError('dependencies is not an array')
            for group in project.get('optional-dependencies',{}).values():
                if not isinstance(group,list):raise ValueError('optional dependencies is not an array')
                deps+=group
            for dep in deps:python_dep(dep)
            result['tasks']=project.get('scripts',{})
        elif name in {'environment.yml','environment.yaml'}:
            data=yaml.safe_load(content)
            if not isinstance(data,dict) or not isinstance(data.get('dependencies'),list):raise ValueError('Unsupported environment')
            for dep in data['dependencies']:
                if isinstance(dep,str):
                    if re.fullmatch(r'[^=<>!~]+=[^=]+(?:=[^=]+)?',dep):
                        parts=dep.split('=');dep=parts[0]+'=='+parts[1]
                    python_dep(dep)
                elif isinstance(dep,dict) and list(dep)==['pip'] and isinstance(dep['pip'],list):
                    for entry in dep['pip']:python_dep(entry)
                else:result['unknown']=True
        elif name in {'package.json','composer.json'}:
            data=json.loads(content)
            groups=('dependencies','devDependencies','peerDependencies','optionalDependencies') if name=='package.json' else ('require','require-dev')
            for group in groups:
                for dep,version in data.get(group,{}).items():add(dep,version)
            tasks=data.get('scripts',{})
            if isinstance(tasks,dict):result['tasks']={k:v for k,v in tasks.items() if isinstance(v,str)}
        elif name=='cargo.toml':
            data=tomllib.loads(content)
            tables=[data,*data.get('target',{}).values()]
            if 'workspace' in data:tables.append(data['workspace'])
            for table in tables:
                for group in ('dependencies','dev-dependencies','build-dependencies'):
                    for dep,value in table.get(group,{}).items():
                        if isinstance(value,dict):
                            if any(k in value for k in ('path','git','workspace')):result['unknown']=True
                            if 'version' not in value:continue
                            value=value['version']
                        add(dep,value,'cargo')
        elif name=='go.mod':
            inside=False
            for line in lines:
                line=line.split('//')[0].strip()
                if line=='require (':inside=True;continue
                if inside and line==')':inside=False;continue
                if line.startswith(('replace ','exclude ')):result['unknown']=True
                if line.startswith('require ') or inside:
                    bits=line.removeprefix('require ').split()
                    if len(bits)==2:add(bits[0],bits[1],'minimum')
                    else:result['unknown']=True
            if not re.search(r'^module\s+\S+',content,re.M) or inside:result['unknown']=True
        elif name=='pubspec.yaml':
            data=yaml.safe_load(content)
            for group in ('dependencies','dev_dependencies'):
                for dep,version in (data.get(group) or {}).items():
                    if isinstance(version,dict):
                        if version.get('sdk')=='flutter':continue
                        result['unknown']=True
                    else:add(dep,version or '')
        elif name=='pom.xml' or PurePosixPath(path).suffix.lower() in {'.csproj','.fsproj','.vbproj'}:
            if re.search(r'<!\s*(DOCTYPE|ENTITY)',content,re.I):raise ValueError('DTD not supported')
            tree=ET.fromstring(content)
            if name=='pom.xml':
                for dep in tree.findall('.//{*}dependencies/{*}dependency'):
                    artifact=dep.findtext('{*}artifactId');version=dep.findtext('{*}version')
                    if not artifact or version is None:result['unknown']=True
                    else:add(artifact,version,'minimum')
            else:
                for dep in tree.iter():
                    if dep.tag.split('}')[-1]!='PackageReference':continue
                    version=dep.get('Version') or dep.findtext('Version')
                    if version is None:result['unknown']=True
                    else:add(dep.get('Include','package'),version,'minimum')
        else:
            result['unknown']=True
            result['reason']='Manifest recognized; dependency syntax is not yet parsed safely.'
    except (ValueError,TypeError,AttributeError,KeyError,ET.ParseError,yaml.YAMLError):
        result['unknown']=True;result['reason']='Malformed, dynamic, or unsupported manifest syntax.'
    if result['unknown'] and not result['reason']:result['reason']='Some dependency declarations cannot be evaluated statically.'
    return result

def test_artifact(path):
    if not in_scope(path):return False
    p=PurePosixPath(path);name=p.name.lower();parts=[x.lower() for x in p.parts]
    return bool(re.search(r'(^test_|_test\.|\.test\.|\.spec\.|test\.(java|kt|cs|swift)$|spec\.(rb|hs)$)',name) or
                any(x in {'test','tests','__tests__','spec','specs'} for x in parts[:-1]) and p.suffix.lower() in EXTENSIONS)

def resolved_entry(paths,files,docs):
    """Find a documented script, declared package task, or native build target."""
    candidates=[]
    parsed=[parse_manifest(p,files[p]) for p in paths if is_manifest(p) and p in files]
    for doc in docs:
        for number,line in enumerate(files.get(doc,'').splitlines(),1):
            script=re.search(r'\b(?:python3?|node|ruby|php|Rscript|bash|sh|pwsh|perl|lua|julia|deno\s+run)\s+(?:-File\s+)?([\w./-]+\.[\w]+)',line)
            if script:
                target=script[1].removeprefix('./')
                relative=str(PurePosixPath(doc).parent/target)
                if target in paths or relative in paths:candidates.append((doc,number))
            task=re.search(r'\b(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?([\w:-]+)',line)
            if task and any(task[1] in item['tasks'] for item in parsed):candidates.append((doc,number))
            native=[(r'\bcargo\s+(run|build|test)\b','cargo.toml'),(r'\bgo\s+(run|build|test)\b','go.mod'),
                    (r'\b(?:mvn|mvnw)\s+','pom.xml'),(r'\b(?:gradle|gradlew)\s+','build.gradle'),
                    (r'\b(?:flutter|dart)\s+(run|build|test)\b','pubspec.yaml'),(r'\bmix\s+','mix.exs'),
                    (r'\bswift\s+(run|build|test)\b','package.swift'),(r'\bcmake\s+','cmakelists.txt')]
            if any(re.search(pattern,line) and any(PurePosixPath(p).name.lower()==manifest for p in paths) for pattern,manifest in native):candidates.append((doc,number))
            if re.search(r'\bdotnet\s+(run|build|test)\b',line) and any(PurePosixPath(p).suffix.lower() in {'.csproj','.fsproj','.vbproj'} for p in paths):candidates.append((doc,number))
            make=re.search(r'\bmake(?:\s+([\w-]+))?\s*$',line.strip(' `$'))
            if make:
                for p in paths:
                    if PurePosixPath(p).name.lower()=='makefile' and p in files and re.search(r'^'+(re.escape(make[1]) if make[1] else r'[\w-]+')+r'\s*:',files[p],re.M):candidates.append((doc,number))
    return candidates
