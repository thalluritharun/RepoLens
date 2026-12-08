import pytest
from repolens.engine import Snapshot, analyze, score, RULES
from repolens.reports import markdown

GOOD_README='''# Overview
This project implements a research experiment.
## Installation
pip install -r requirements.txt
python train.py
Expected output: a model file.
Dataset source: https://example.org/dataset
Download the dataset from the source.
Preprocess the dataset with the supplied script.
pytest
Expected accuracy: 90 percent; tolerance 1 percent.
## Citation
Cite the paper.
## Version 1.0
Initial release.
'''

def snap(files=None,**kw):
    files=files or {}
    return Snapshot('example/research','a'*40,list(files),files,**kw)

def by_id(report,rule): return next(r for r in report['results'] if r['rule_id']==rule)

def test_catalog_and_complete_report():
    assert len(RULES)==18 and sum(r[2] for r in RULES)==100
    s=snap({'README.md':GOOD_README,'requirements.txt':'numpy==2.0.0','train.py':'','tests/test_train.py':'','LICENSE':'MIT'})
    report=analyze(s)
    assert report['score']==100 and report['coverage']==100
    assert report==analyze(s)
    ev=by_id(report,'RUN01')['evidence'][0]
    assert s.files[ev['path']].splitlines()[ev['line']-1]==ev['excerpt']
    assert '/blob/'+s.commit+'/' in ev['url']

def test_unknown_not_silently_removed():
    result=score([{'weight':60,'status':'PASS'},{'weight':20,'status':'FAIL'},{'weight':20,'status':'UNKNOWN'}])
    assert result==dict(score=60.0,coverage=80.0,possible_max=80.0,provisional=False)
    assert score([{'weight':100,'status':'UNKNOWN'}])['provisional']
    assert score([{'weight':100,'status':'FAIL'}])['score']==0
    assert score([{'weight':100,'status':'NOT_APPLICABLE'}])['score'] is None
    assert score([{'weight':60,'status':'PASS'},{'weight':40,'status':'NOT_APPLICABLE'}])['score']==100

def test_missing_readme_versus_unavailable_readme():
    assert by_id(analyze(snap()),'DOC01')['status']=='FAIL'
    s=Snapshot('a/b','c', ['README.md'],{},skipped={'README.md':'too large'})
    for rule in ['DOC01','DOC02','DOC03','RUN01']:
        assert by_id(analyze(s),rule)['status']=='UNKNOWN'
    assert by_id(analyze(snap(tree_complete=False)),'DOC01')['status']=='UNKNOWN'

@pytest.mark.parametrize('content',['-r base.txt','numpy @ https://example.com/pkg.whl','numpy' + chr(92),'numpy>=2\n--index-url https://example.com'])
def test_unsupported_dependency_syntax(content):
    result=by_id(analyze(snap({'requirements.txt':content})),'ENV02')
    assert result['status']=='UNKNOWN' or content.startswith('numpy @') and result['status']=='FAIL'

def test_unpinned_dependency():
    result=by_id(analyze(snap({'requirements.txt':'numpy==2.0\npandas'})),'ENV02')
    assert result['status']=='FAIL' and result['evidence'][0]['line']==2

def test_dynamic_and_invalid_manifests_are_unknown():
    for path,content in [('pyproject.toml','[project]\ndynamic = ["dependencies"]'),('environment.yml','- not-a-mapping'),('pyproject.toml','[bad')]:
        assert by_id(analyze(snap({path:content})),'ENV02')['status']=='UNKNOWN'

def test_dataset_absence_is_not_inapplicable():
    assert by_id(analyze(snap()),'DATA01')['status']=='UNKNOWN'
    s=snap({'README.md':'No external data is required.'})
    assert by_id(analyze(s),'DATA01')['status']=='NOT_APPLICABLE'

def test_markdown_escapes_untrusted_content():
    r=analyze(snap({'README.md':'This project is <script>alert(1)</script> [x](javascript:evil)'}))
    exported=markdown(r)
    assert '<script>' not in exported and '[x](javascript:evil)' not in exported
    assert r['commit'] in exported


def test_unavailable_citation_is_unknown():
    s=Snapshot('a/b','c',['CITATION.cff'],{},skipped={'CITATION.cff':'unavailable'})
    assert by_id(analyze(s),'TRACE02')['status']=='UNKNOWN'
