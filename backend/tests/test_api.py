import os
os.environ['DATABASE_URL']='sqlite://'
from contextlib import nullcontext
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from repolens import api, store, jobs, maintenance
from repolens.engine import Snapshot, analyze
import pytest
import time

@pytest.fixture(autouse=True)
def db(monkeypatch):
    engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
    store.Session.configure(bind=engine)
    store.Base.metadata.create_all(engine)
    monkeypatch.setattr(api,'init_db',lambda:None)
    monkeypatch.setattr(api.redis,'lock',lambda *a,**k:nullcontext())
    monkeypatch.setattr(api.redis,'eval',lambda *a:1)
    monkeypatch.setattr(type(api.queue),'count',property(lambda s:0))
    monkeypatch.setattr(api,'enqueue',lambda sid:None)
    yield
    engine.dispose()

def test_private_history_exports_and_deletion():
    with TestClient(api.app) as a,TestClient(api.app) as b:
        created=a.post('/api/scans',json={'url':'https://github.com/o/r'})
        assert created.status_code==202
        scan_id=created.json()['id']
        assert len(a.get('/api/scans').json())==1 and b.get('/api/scans').json()==[]
        for suffix in ['', '/export']:
            assert b.get('/api/scans/'+scan_id+suffix).status_code==404
        assert b.delete('/api/scans/'+scan_id).status_code==404
        assert a.get('/api/scans/'+scan_id+'/export').status_code==409
        report=analyze(Snapshot('o/r','abc',[],{}))
        with store.Session.begin() as db:
            scan=db.get(store.Scan,scan_id);scan.report=report;scan.status='partial'
        assert a.get('/api/scans/'+scan_id+'/export').json()==report
        assert 'RepoLens audit' in a.get('/api/scans/'+scan_id+'/export?format=markdown').text
        assert a.get('/api/scans/'+scan_id+'/export?format=html').status_code==422
        assert a.delete('/api/scans/'+scan_id).status_code==204
        assert a.get('/api/scans/'+scan_id).status_code==404

def test_active_scan_origin_and_invalid_url():
    with TestClient(api.app) as client:
        assert client.post('/api/scans',json={'url':'https://evil.test/a/b'}).status_code==422
        assert client.post('/api/scans',json={'url':'https://github.com/a/b'},headers={'origin':'https://evil.test'}).status_code==403
        assert client.post('/api/scans',json={'url':'https://github.com/a/b'}).status_code==202
        assert client.post('/api/scans',json={'url':'https://github.com/a/b'}).status_code==409

def test_failed_enqueue_preserves_scan(monkeypatch):
    def fail(*a): raise RuntimeError('redis down')
    monkeypatch.setattr(api,'enqueue',fail)
    with TestClient(api.app) as client:
        created=client.post('/api/scans',json={'url':'https://github.com/a/b'})
        assert created.status_code==202
        assert client.get('/api/scans/'+created.json()['id']).json()['error']=='Waiting for queue recovery.'

def test_rate_limit(monkeypatch):
    monkeypatch.setattr(api.redis,'eval',lambda *a:11)
    with TestClient(api.app) as client:
        assert client.post('/api/scans',json={'url':'https://github.com/a/b'}).status_code==429

def test_no_resurrection_after_delete():
    jobs.set_state('deleted','completed',report={'score':100})
    with store.Session() as db: assert db.get(store.Scan,'deleted') is None

def test_job_is_idempotent(monkeypatch):
    with store.Session.begin() as db:db.add(store.Scan(id='done',owner='owner',repository='o/r',status='completed'))
    monkeypatch.setattr(jobs,'GitHub',lambda:pytest.fail('Completed job ran again'))
    jobs.run_scan('done')

def test_stalled_and_expired_scans(monkeypatch):
    now=time.time()
    with store.Session.begin() as db:
        db.add(store.Scan(id='stalled',owner='a',repository='o/r',status='fetching',updated=now-400))
        db.add(store.Scan(id='old',owner='a',repository='o/r',status='completed',created=now-31*86400))
    maintenance.tick()
    with store.Session() as db:
        assert db.get(store.Scan,'stalled').status=='timed_out'
        assert db.get(store.Scan,'old') is None


def test_reconciliation_retries_lost_queue_entry(monkeypatch):
    from rq.exceptions import NoSuchJobError
    def missing(*args,**kwargs): raise NoSuchJobError('gone')
    monkeypatch.setattr(maintenance.Job,'fetch',missing)
    retried=[]
    monkeypatch.setattr(maintenance,'enqueue',retried.append)
    with store.Session.begin() as db:
        db.add(store.Scan(id='lost',owner='a',repository='o/r',status='queued',attempts=1,created=time.time()-60,updated=time.time()-60))
    maintenance.tick()
    assert retried==['lost']


def test_reconciliation_bounds_retries(monkeypatch):
    from rq.exceptions import NoSuchJobError
    def missing(*args,**kwargs): raise NoSuchJobError('gone')
    monkeypatch.setattr(maintenance.Job,'fetch',missing)
    monkeypatch.setattr(maintenance,'enqueue',lambda sid:pytest.fail('Retry budget exceeded'))
    with store.Session.begin() as db:
        db.add(store.Scan(id='lost',owner='a',repository='o/r',status='queued',attempts=3,created=time.time()-60,updated=time.time()-60))
    maintenance.tick()
    with store.Session() as db:assert db.get(store.Scan,'lost').status=='failed'


def test_ai_review_is_owned_validated_and_saved(monkeypatch):
    import json
    import httpx
    from repolens import ai

    monkeypatch.setenv('OPENAI_API_KEY', 'test-key')
    calls = []

    def provider(url, **kwargs):
        assert url == 'https://api.openai.com/v1/chat/completions'
        payload = kwargs['json']
        rows = json.loads(payload['messages'][1]['content'])['findings']
        assert rows and all(row['status'] in {'FAIL', 'UNKNOWN'} for row in rows)
        assert not any('evidence' in row for row in rows)
        calls.append(rows)
        notes = [{'rule_id': row['rule_id'], 'explanation': 'The scan could not find enough evidence.',
                  'suggestion': 'Add the relevant instructions to your README.'} for row in rows]
        if len(calls) == 1:
            notes[0]['rule_id'] = 'INVENTED'
        message = {'content': json.dumps({'findings': notes, 'installation_guide': {'steps': [], 'gaps': ['Setup instructions unavailable.']}})}
        return httpx.Response(200, json={'choices': [{'finish_reason': 'stop', 'message': message}]},
                              request=httpx.Request('POST', url))

    monkeypatch.setattr(ai.httpx, 'post', provider)
    with TestClient(api.app) as client, TestClient(api.app) as stranger:
        scan_id = client.post('/api/scans', json={'url': 'https://github.com/o/r'}).json()['id']
        path = f'/api/scans/{scan_id}'
        report = analyze(Snapshot('o/r', 'abc', [], {}))
        with store.Session.begin() as db:
            scan = db.get(store.Scan, scan_id)
            scan.report = {**report, 'ai_error': 'Previous review timed out.'}
            scan.status = 'partial'
        assert stranger.post(path + '/ai').status_code == 404
        assert client.post(path + '/ai').status_code == 502
        assert 'ai_review' not in client.get(path).json()['report']
        review = client.post(path + '/ai')
        assert review.status_code == 200
        assert client.post(path + '/ai').json() == review.json()
        assert len(calls) == 2
        stored = client.get(path).json()['report']
        assert stored.pop('ai_review') == review.json()
        assert stored == report
