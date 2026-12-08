"""Run `python -m repolens.cli --demo` to learn without external services."""
import argparse
import hashlib
import json
from pathlib import Path
from .engine import Snapshot, analyze
from .github import GitHub, validate_url, selected
from .reports import markdown

DEMO={
 'README.md': '# Overview\nThis project implements a small research experiment.\n## Installation\npip install -r requirements.txt\npython train.py\nExpected output: a model file.\nDataset source: https://example.org/dataset\nDownload the dataset.\nPreprocess the dataset.\npytest\nExpected accuracy: 90 percent, tolerance 1 percent.\n## Citation\nCite this experiment.\n## Version 1.0\nInitial release.\n',
 'requirements.txt':'numpy==2.0.0\npandas\n',
 'train.py':'# Demonstration only; this file is never executed.\n',
 'tests/test_train.py':'# Test presence is inspected; tests are not executed.\n',
 'LICENSE':'MIT\n',
}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    source=parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--demo',action='store_true')
    source.add_argument('--path',type=Path)
    source.add_argument('--url')
    parser.add_argument('--format',choices=['json','markdown'],default='json')
    args=parser.parse_args()
    if args.demo: snapshot=Snapshot('example/research-demo','demo-local',list(DEMO),DEMO)
    elif args.path:
        root=args.path.resolve(); files={};paths=[];skipped={};total=0
        if not root.is_dir(): parser.error('--path must be a directory')
        for path in sorted(root.rglob('*')):
            rel=path.relative_to(root).as_posix()
            if any(p in {'.git','.venv','node_modules','.next','__pycache__'} for p in path.relative_to(root).parts):continue
            if not path.is_file():continue
            paths.append(rel)
            if not selected(rel):continue
            try:
                if path.is_symlink() or path.resolve().is_relative_to(root) is False:raise ValueError('Symlink or out-of-root path excluded.')
                if path.stat().st_size>512*1024 or len(files)>=200 or total+path.stat().st_size>10*1024*1024:raise ValueError('Acquisition limit reached.')
                raw=path.read_bytes();total+=len(raw)
                files[rel]=raw.decode('utf-8-sig')
            except (ValueError,OSError) as exc:skipped[rel]=str(exc)
        fingerprint=hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()
        snapshot=Snapshot('local/'+root.name,'local-'+fingerprint[:12],paths,files,skipped=skipped)
    else:
        gh=GitHub()
        try:snapshot=gh.snapshot(validate_url(args.url))
        finally:gh.client.close()
    report=analyze(snapshot)
    if not args.url:
        report['limitations'].append('Local/demo snapshot: source links are unavailable; the snapshot identifier is not a Git commit.')
        for result in report['results']:
            for evidence in result['evidence']:evidence['url']=''
    print(json.dumps(report,indent=2,ensure_ascii=False) if args.format=='json' else markdown(report))

if __name__=='__main__':main()
