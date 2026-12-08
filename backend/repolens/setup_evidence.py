"""Small, commit-pinned source index for AI installation guides."""
from fnmatch import fnmatchcase
import json
import re
import tomllib
from pathlib import PurePosixPath
from urllib.parse import quote
import yaml

from .ecosystems import COMPOSE_FILES, ENV_TEMPLATES, RUNTIME_FILES, in_scope, is_lock, is_manifest

# Only expose familiar, literal commands. Never run commands from a repository.
COMMAND = re.compile(
    r'(?:npm (?:ci|install|start|test|run (?:dev|build|start|test))|'
    r'(?:pnpm|yarn|bun) (?:install|dev|build|start|test)|'
    r'(?:python3? -m )?pip install (?:-r requirements[.\w/-]*\.txt|-r requirements\.txt|-e \.|\.)|'
    r'python3? -m (?:venv \.venv|pytest)|uv (?:sync|run pytest)|'
    r'cargo (?:build|test|run)|go (?:mod download|build \./\.\.\.|test \./\.\.\.)|'
    r'bundle install|composer install|dotnet (?:restore|build|test)|docker compose up(?: --build)?|'
    r'flutter pub get|pytest)'
)
SETUP = re.compile(r'\b(install(?:ation)?|set[ -]?up|quick[ -]?start|getting started|prerequisites?|requirements?|requires?|dependencies|running locally|development)\b', re.I)
SENSITIVE = re.compile(r'(?:api[_ -]?key|password|secret|access[_ -]?token|private[_ -]?key|://[^/\s]+@)', re.I)
VERSION = re.compile(r'[v0-9][\d.<>=!~^*|, +\-]{0,39}')
VERSION_RANGE = re.compile(r'[v0-9<>=!~^][\d.<>=!~^*|, +\-]{0,39}')
NAME = re.compile(r'[A-Za-z][\w.:-]{0,63}', re.ASCII)
ENV_NAME = re.compile(r'^\s*(?:export +)?([A-Za-z_][A-Za-z0-9_]*)\s*=')


def node_projects(files, local_files, add):
    workspaces = {}
    for path, content in files.items():
        if PurePosixPath(path).name.lower() != 'package.json':
            continue
        try:
            package = json.loads(content)
        except ValueError:
            continue
        if isinstance(package, dict):
            workspaces[PurePosixPath(path).parent] = (path, package)

    for directory, (path, package) in workspaces.items():
        owner = directory
        for parent in directory.parents:
            _, ancestor = workspaces.get(parent, (None, {}))
            patterns = ancestor.get('workspaces', [])
            if isinstance(patterns, dict):
                patterns = patterns.get('packages', [])
            if isinstance(patterns, list) and any(isinstance(pattern, str) and
                    fnmatchcase(directory.relative_to(parent).as_posix(), pattern) for pattern in patterns):
                owner = parent
                break

        owner_path, root = workspaces[owner]
        manager_field = str(root.get('packageManager', ''))
        declared = re.fullmatch(r'(npm|pnpm|yarn|bun)@([\d.]+)(?:\+sha(?:224|512)\.[a-f0-9]+)?', manager_field)
        locks = {'npm': ('package-lock.json', 'npm-shrinkwrap.json'), 'pnpm': ('pnpm-lock.yaml',),
                 'yarn': ('yarn.lock',), 'bun': ('bun.lock', 'bun.lockb')}
        local_locks = {name: next((local_files[owner][lock] for lock in names if lock in local_files[owner]), None)
                       for name, names in locks.items()}
        detected = [name for name, lock in local_locks.items() if lock]
        manager = declared[1] if declared else (detected[0] if len(detected) == 1 else None)
        if not manager and not (detected or manager_field or 'deno.json' in local_files[owner] or 'deno.jsonc' in local_files[owner]):
            manager = 'npm'
        engines = package.get('engines')
        version = str(engines.get('node', '')) if isinstance(engines, dict) else ''
        if VERSION_RANGE.fullmatch(version):
            add(path, f'Use a Node.js version matching the declared constraint {version}.',
                'prerequisites', 'Install the required Node.js version')
        elif directory == owner and not {'.nvmrc', '.node-version'}.intersection(local_files[directory]):
            add(path, 'Install Node.js. The package manifest does not specify a Node.js version.',
                'prerequisites', 'Install Node.js')
        if directory == owner:
            if manager:
                locked = local_locks[manager]
                command = 'npm ci' if manager == 'npm' and locked else f'{manager} install'
                tool = f'{manager} {declared[2]}' if declared else manager
                add(locked or owner_path, f'Use {tool} to install this project’s dependencies.',
                    'dependencies', 'Install JavaScript dependencies', command)
            else:
                add(owner_path, 'Confirm the intended package manager before installing dependencies.',
                    'dependencies', 'Choose the package manager')
        scripts = package.get('scripts')
        if not manager or not isinstance(scripts, dict):
            continue
        for stage, choices, title in [
            ('launch', ('dev', 'start', 'serve'), 'Start the project'),
            ('verification', ('test', 'build', 'lint'), 'Verify the setup'),
        ]:
            task = next((name for name in choices if isinstance(scripts.get(name), str) and scripts[name].strip()), None)
            if task:
                add(path, f'Run the declared {task} script from this package.',
                    stage, title, f'{manager} run {task}')


def project_configs(snapshot, add):
    files = snapshot.files
    local_files = {}
    for path in sorted(snapshot.paths):
        parsed = PurePosixPath(path)
        name = parsed.name.lower()
        if in_scope(path) and (name in ENV_TEMPLATES or name in RUNTIME_FILES or name in COMPOSE_FILES
                               or is_manifest(path) or is_lock(path)):
            local_files.setdefault(parsed.parent, {})[name] = path

    node_projects(files, local_files, add)
    for directory, names in local_files.items():
        for name, runtime in RUNTIME_FILES.items():
            path = names.get(name)
            version = files.get(path, '').strip()
            if VERSION.fullmatch(version):
                add(path, f'Set up {runtime} using the project’s version {version}.',
                    'prerequisites', f'Install {runtime} {version}', line=1)

        for name in sorted(ENV_TEMPLATES.intersection(names)):
            path = names[name]
            keys = list(dict.fromkeys(match[1] for line in files.get(path, '').splitlines()
                                      if (match := ENV_NAME.match(line))))
            if keys:
                variables = ', '.join(keys[:12])
                remaining = f' The template lists {len(keys) - 12} more variables.' if len(keys) > 12 else ''
                target = '.env.local' if name == '.env.local.example' else '.env'
                add(path, f'Use the template to set {variables} in your local environment.'
                    f' If the project loads {target}, copy the template to that name.'
                    f' Get the required values from the services or maintainers.{remaining}',
                    'configuration', 'Set environment variables')

        compose_path = next((names[name] for name in COMPOSE_FILES if names.get(name) in files), None)
        if compose_path:
            try:
                compose = yaml.safe_load(files[compose_path])
            except (ValueError, yaml.YAMLError, RecursionError):
                compose = None
            services = compose.get('services') if isinstance(compose, dict) else None
            if isinstance(services, dict) and services:
                names_text = ', '.join(key for key in list(services)[:8]
                                       if isinstance(key, str) and NAME.fullmatch(key))
                add(compose_path, f'For a container-based setup, install Docker with Compose and start the services.'
                    + (f' Services declared here include {names_text}.' if names_text else ''),
                    'launch', 'Start the Docker Compose services', 'docker compose up --build')

        pyproject = names.get('pyproject.toml')
        try:
            spec = tomllib.loads(files[pyproject]) if pyproject in files else {}
        except ValueError:
            spec = {}
        project = spec.get('project')
        project = project if isinstance(project, dict) else {}
        version = project.get('requires-python')
        if isinstance(version, str) and VERSION_RANGE.fullmatch(version):
            add(pyproject, f'Use a Python version matching {version}.',
                'prerequisites', 'Install a compatible Python version')

        if (env := next((names[name] for name in ('environment.yml', 'environment.yaml') if name in names), None)):
            add(env, 'Install Conda, create the declared environment, and activate it before running the project.',
                'dependencies', 'Create the Conda environment', f'conda env create -f {PurePosixPath(env).name}')
        elif pyproject and 'uv.lock' in names:
            add(pyproject, 'Install uv and sync the Python environment from the project lockfile.',
                'dependencies', 'Sync the Python environment', 'uv sync')
        elif pyproject and 'poetry.lock' in names:
            add(pyproject, 'Install Poetry and install the dependencies using the project lockfile.',
                'dependencies', 'Install dependencies with Poetry', 'poetry install')
        elif (requirements := names.get('requirements.txt')) or (project and 'build-system' in spec):
            source = requirements or pyproject
            command = f'python -m pip install -r {PurePosixPath(requirements).name}' if requirements else 'python -m pip install .'
            add(source, 'Install Python, create a virtual environment, and activate it for your shell before installing dependencies.',
                'prerequisites', 'Create a Python virtual environment', 'python -m venv .venv')
            add(source, 'Run this with the virtual environment active to install the declared packages.',
                'dependencies', 'Install Python dependencies', command)

        scripts = project.get('scripts')
        if isinstance(scripts, dict):
            tasks = ', '.join(name for name in list(scripts)[:6] if NAME.fullmatch(name))
            if tasks:
                add(pyproject, f'After installing the project, choose a declared console command for your task. Available commands include {tasks}.',
                    'launch', 'Use the packaged Python commands')

        for manifest, title, text, command in [
            ('go.mod', 'Download Go modules', 'Install Go and fetch the declared modules.', 'go mod download'),
            ('cargo.toml', 'Build the Rust project', 'Install Rust with Cargo and fetch dependencies by building the project.',
             'cargo build --locked' if 'cargo.lock' in names else 'cargo build'),
            ('pom.xml', 'Build the Maven project', 'Install a JDK and Maven, then resolve dependencies and build the project.', 'mvn package'),
            ('composer.json', 'Install PHP dependencies', 'Install PHP and Composer, then install the project dependencies.', 'composer install'),
            ('gemfile', 'Install Ruby gems', 'Install Ruby and Bundler, then install the project dependencies.', 'bundle install'),
        ]:
            if manifest in names:
                add(names[manifest], text, 'dependencies', title, command)

        if 'go.mod' in names:
            add(names['go.mod'], 'Run the module’s test suite to check the environment.',
                'verification', 'Verify the Go module', 'go test ./...')


def collect(snapshot, report):
    sources = []
    base = f'https://github.com/{snapshot.repository}/blob/{snapshot.commit}/'
    def add(path, line, text, command=None, **metadata):
        sources.append(dict(path=path, line=line, text=text, command=command,
                            url=base + quote(path, safe='/') + (f'#L{line}' if line else ''), **metadata))

    config = []
    def add_config(path, text, stage, title, command=None, *, line=None):
        directory = PurePosixPath(path).parent.as_posix()
        config.append(dict(path=path, line=line, text=text, command=command, title=title,
                           stage=stage, directory=directory, origin='inferred' if command else 'detected'))

    project_configs(snapshot, add_config)
    stages = ('prerequisites', 'dependencies', 'configuration', 'launch', 'verification')
    # Reserve room for each stage and prefer the shallowest projects in large monorepos.
    for stage in stages:
        entries = sorted((entry for entry in config if entry['stage'] == stage),
                         key=lambda entry: (entry['path'].count('/'), entry['path']))
        for entry in entries[:4]:
            add(**entry)
    doc_limit = len(sources) + 25

    docs = sorted((p for p in snapshot.files if PurePosixPath(p).stem.lower() in
                   {'readme', 'install', 'installation', 'getting-started', 'quickstart', 'setup'}),
                  key=lambda p: (p.count('/'), p.lower()))
    for path in docs[:6]:
        section = False
        saved = 0
        for number, raw in enumerate(snapshot.files[path].splitlines()[:1600], 1):
            line = raw.strip()
            if line.startswith('#'):
                section = bool(SETUP.search(line))
            cmd = line.strip('\x60').removeprefix('$ ').strip()
            command = cmd if COMMAND.fullmatch(cmd) else None
            if not (command or (not line.startswith(('#', '\x60', '<', '!')) and
                    (section or SETUP.search(line)) and 4 <= len(line) <= 240)):
                continue
            if SENSITIVE.search(line):
                continue
            add(path, number, line, command)
            saved += 1
            if saved >= 12 or len(sources) >= doc_limit:
                break
        if len(sources) >= doc_limit:
            break
    covered = {source['path'] for source in sources}
    for path in [path for path in report.get('profile', {}).get('manifests', []) if path not in covered][:6]:
        add(path, None, 'Dependency or build manifest present. Check this file for runtime and build requirements.')
    return sources

