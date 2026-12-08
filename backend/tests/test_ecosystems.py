import base64
import json
from pathlib import Path
import httpx
import pytest
from repolens.engine import Snapshot, analyze
from repolens.ecosystems import parse_manifest, selected, profile
from repolens.github import GitHub
from repolens.methodology import methodology

def report(files, complete=True, missing=()):
    return analyze(Snapshot('example/project','a'*40,list(files)+list(missing),files,tree_complete=complete))

def result(data,rule):return next(r for r in data['results'] if r['rule_id']==rule)

@pytest.mark.parametrize('manifest,content,lock,command,source,test',[
 ('package.json',json.dumps({'dependencies':{'react':'^19.0.0'},'scripts':{'start':'node index.js'}}),'package-lock.json','npm start','index.js','tests/index.test.js'),
 ('Cargo.toml','[package]\nname="app"\nversion="1.0.0"\n[dependencies]\nserde="1.0"','Cargo.lock','cargo run','src/main.rs','tests/integration.rs'),
 ('go.mod','module example.org/app\n\ngo 1.23\nrequire example.org/lib v1.2.3','go.sum','go run ./cmd/app','cmd/app/main.go','main_test.go'),
 ('pom.xml','<project><dependencies><dependency><artifactId>lib</artifactId><version>1.0.0</version></dependency></dependencies></project>',None,'mvn package','src/main/java/App.java','src/test/java/AppTest.java'),
 ('App.csproj','<Project><ItemGroup><PackageReference Include="X" Version="1.2.3"/></ItemGroup></Project>','packages.lock.json','dotnet run','App.cs','tests/AppTest.cs'),
 ('composer.json','{"require":{"lib/a":"^1.2"}}','composer.lock','php main.php','main.php','tests/MainTest.php'),
 ('pubspec.yaml','name: app\ndependencies:\n  http: ^1.0.0','pubspec.lock','flutter run','lib/main.dart','test/widget_test.dart'),
 ('requirements.txt','numpy>=2','uv.lock','python main.py','main.py','tests/test_main.py'),
])
def test_supported_ecosystem_checks(manifest,content,lock,command,source,test):
    files={manifest:content,'README.md':'# Overview\nThis project provides a demo.\n## Setup\n'+command+'\n',source:'',test:''}
    if lock:files[lock]='resolution record'
    data=report(files)
    assert result(data,'ENV01')['status']=='PASS'
    assert result(data,'ENV02')['status']=='PASS'
    assert result(data,'RUN01')['status']=='PASS'
    assert result(data,'RUN02')['status']=='PASS'
    assert result(data,'TEST01')['status']=='PASS'
    if lock:assert result(data,'ENV03')['status']=='PASS'
    assert data['engine_version']=='0.2.0'
    assert data['profile']['kind']=='software'

@pytest.mark.parametrize('path,content',[
 ('Gemfile',"source 'https://rubygems.org'\ngem 'rails'"),
 ('build.gradle','dependencies { implementation "org:lib:1.0" }'),
 ('Package.swift','// swift package definition'),
 ('CMakeLists.txt','project(example)'),
 ('mix.exs','defmodule MixProject do end'),
 ('DESCRIPTION','Package: example'),
 ('build.zig','const std = @import("std");'),
])
def test_recognized_but_unparsed_is_unknown(path,content):
    data=report({path:content})
    assert result(data,'ENV01')['status']=='PASS'
    assert result(data,'ENV02')['status']=='UNKNOWN'
    assert data['profile']['dependency_parsers'][0]['complete'] is False

def test_no_external_dependencies_are_not_failed():
    data=report({'package.json':'{"name":"plain","scripts":{"start":"node index.js"}}','index.js':''})
    assert result(data,'ENV02')['status']=='NOT_APPLICABLE'
    assert result(data,'ENV03')['status']=='NOT_APPLICABLE'

def test_unknown_language_is_audited_without_python_requirements():
    data=report({'program.customlang':'example','README.md':'# Overview\nThis project is an example.'})
    assert data['profile']['kind']=='generic'
    assert result(data,'ENV01')['status']=='UNKNOWN'
    assert result(data,'DOC01')['status']=='PASS'
    assert 'Python' not in result(data,'ENV01')['recommendation']

def test_documentation_and_static_site_profiles_differ():
    documentation=report({'README.md':'# Overview\nThis project is a reading list.','guide/intro.md':'# Introduction'})
    assert documentation['profile']['kind']=='documentation'
    for rule in ('ENV01','ENV02','ENV03','RUN01','RUN02','RUN03','TEST01','TEST02','TEST03','DATA01'):
        assert result(documentation,rule)['status']=='NOT_APPLICABLE'
    static=report({'index.html':'<h1>Hello</h1>','README.md':'Open index.html in a browser.'})
    assert static['profile']['kind']=='software'
    assert result(static,'RUN01')['status']=='PASS'
    assert result(static,'ENV01')['status']=='UNKNOWN'
    assert result(documentation,'DOC01')['status']=='PASS'

def test_partial_inventory_never_claims_docs_only():
    data=report({'README.md':'A project'},complete=False)
    assert data['profile']['kind']=='generic'
    assert result(data,'ENV01')['status']=='UNKNOWN'
    unread=report({},missing=['README.md'])
    assert unread['profile']['kind']=='generic'
    assert result(unread,'RUN01')['status']=='UNKNOWN'

def test_dataset_files_enable_data_checks():
    data=report({'records.csv':'a,b','README.md':'# Dataset\nDataset source: https://example.org/source\nDownload the dataset.\nPreprocess the dataset.'})
    assert data['profile']['kind']=='data'
    assert result(data,'DATA01')['status']=='PASS'

def test_no_dataset_statement_does_not_conflict_with_itself():
    data=report({'app.js':'','README.md':'No external datasets are required.'})
    assert result(data,'DATA01')['status']=='NOT_APPLICABLE'
    conflict=report({'app.js':'','README.md':'No external data is required.\nDownload the training dataset.'})
    assert result(conflict,'DATA01')['status']=='UNKNOWN'

def test_nested_manifests_are_all_evaluated_and_vendor_excluded():
    files={'web/package.json':'{"dependencies":{"react":"^19"}}','web/package-lock.json':'{}',
           'api/requirements.txt':'fastapi','api/main.py':'','web/index.ts':'',
           'node_modules/irrelevant/package.json':'not json'}
    data=report(files)
    assert set(data['profile']['ecosystems'])=={'Python','JavaScript/TypeScript'}
    assert len(data['profile']['manifests'])==2
    assert result(data,'ENV02')['status']=='FAIL'
    assert result(data,'ENV03')['status']=='FAIL'
    assert result(data,'ENV02')['evidence'][0]['path']=='api/requirements.txt'

def test_one_lock_does_not_cover_unrelated_workspace():
    data=report({'package-lock.json':'{}','packages/child/package.json':'{"dependencies":{"x":"^1.0"}}'})
    assert result(data,'ENV03')['status']=='UNKNOWN'

@pytest.mark.parametrize('path,content',[
 ('package.json','{invalid'),('package.json','{"dependencies":{"x":"workspace:*"}}'),
 ('Cargo.toml','[dependencies]\nx={workspace=true}'),('go.mod','module example.org/a\nreplace x => ../x'),
 ('App.csproj','<Project><PackageReference Include="x" /></Project>'),
 ('pom.xml','<!DOCTYPE test [<!ENTITY foo "bar">]><project/>'),
 ('pubspec.yaml','dependencies:\n  custom:\n    path: ../custom'),
])
def test_dynamic_or_malformed_dependencies_are_unknown(path,content):
    assert result(report({path:content}),'ENV02')['status']=='UNKNOWN'

def test_rust_and_nuget_bare_versions_are_not_exact_pins():
    rust=parse_manifest('Cargo.toml','[dependencies]\nx="1.2.3"')
    net=parse_manifest('App.csproj','<Project><PackageReference Include="x" Version="1.2.3"/></Project>')
    assert rust['entries'][0][1:3]==(True,False)
    assert net['entries'][0][1:3]==(True,False)

@pytest.mark.parametrize('path',['packages/web/package.json','lib/Cargo.toml','cmd/go.mod','api/App.csproj','README','docs/setup.md','tests/README.md'])
def test_acquisition_includes_nested_metadata(path):assert selected(path)

@pytest.mark.parametrize('path',['node_modules/x/package.json','vendor/x/README.md','target/debug/README.md','.git/config'])
def test_acquisition_excludes_generated_paths(path):assert not selected(path)

@pytest.mark.parametrize('files',[
 {'index.html':'<h1>Hi</h1>','README.md':'Static website'},
 {'package.json':'{"name":"js"}','index.js':'','README.md':'JavaScript'},
 {'README.md':'# Reading list'},
 {'main.rs':'fn main() {}','Cargo.toml':'[package]\nname="demo"\nversion="0.1.0"'},
])
def test_github_accepts_non_python_repository(files):
    entries=[{'type':'blob','mode':'100644','path':path,'size':len(content),'sha':f'blob-{i}'} for i,(path,content) in enumerate(files.items())]
    blobs={e['sha']:files[e['path']] for e in entries}
    def handler(req):
        path=req.url.path
        if path=='/repos/o/r':data={'default_branch':'main','private':False}
        elif '/commits/' in path:data={'sha':'b'*40,'commit':{'tree':{'sha':'tree'}}}
        elif '/trees/' in path:data={'tree':entries,'truncated':False}
        else:data={'encoding':'base64','content':base64.b64encode(blobs[path.rsplit('/',1)[-1]].encode()).decode()}
        return httpx.Response(200,json=data)
    gh=GitHub(httpx.Client(base_url='https://api.github.com',transport=httpx.MockTransport(handler)))
    snap=gh.snapshot('o/r');gh.client.close()
    assert len(analyze(snap)['results'])==18
    assert snap.commit=='b'*40

def test_methodology_matches_engine_weights():
    method=methodology()
    assert sum(r['weight'] for r in method['rules'])==100
    assert sum(method['categories'].values())==100
    assert len(method['rules'])==18
    assert method['engine_version']=='0.2.0'
    assert 'Python' not in method['pipeline'][0]

def test_ui_sources_are_utf8_without_known_mojibake():
    frontend=Path(__file__).resolve().parents[2]/'frontend/app'
    if not frontend.exists():pytest.skip('frontend sources are not in backend container')
    markers=['\u00e2\u20ac','\u00c2\u00b7','\u00c3\u00b7','\ufffd']
    for path in frontend.glob('*.tsx'):
        text=path.read_text(encoding='utf-8-sig')
        assert not any(marker in text for marker in markers),path


def test_license_variants_are_selected_and_inspected():
    for name in ['LICENSE-MIT','LICENSE-APACHE','LICENCE','COPYING.LESSER']:
        assert selected(name)
        assert result(report({name:'License text'}),'TRACE01')['status']=='PASS'

def test_default_make_target_resolves():
    data=report({'Makefile':'all: build\n','README.md':'Run with make\nmake\n','main.c':''})
    assert result(data,'RUN02')['status']=='PASS'


@pytest.mark.parametrize('build_file', ['Makefile','Dockerfile'])
def test_build_setup_counts_without_a_package_manifest(build_file):
    data=report({build_file:'build declaration','main.c':''})
    assert result(data,'ENV01')['status']=='PASS'
    assert result(data,'ENV02')['status']=='UNKNOWN'
