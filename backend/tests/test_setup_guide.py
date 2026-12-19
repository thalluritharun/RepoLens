import json
import httpx
import pytest
from repolens import ai, setup_evidence
from repolens.engine import Snapshot
from repolens.ecosystems import selected
from repolens.reports import markdown


def test_guide_recovers_undocumented_steps_from_project_config(monkeypatch):
    files = {
        'README.md': '# Example\nA fictional example app.',
        'web/package.json': '{"engines":{"node":">=20"},"scripts":{"dev":"example-server","test":"example-test"}}',
        'web/package-lock.json': '{}',
        'web/.env.example': 'DATABASE_URL=secret-placeholder\nexport PUBLIC_MODE=example-mode',
        'web/.env': 'PRIVATE_KEY=never-send-this',
        'api/requirements.txt': 'fastapi==0.115.0',
        'api/.python-version': '3.12',
        'compose.yaml': 'services:\n  db:\n    image: postgres:17\n  cache:\n    image: redis:7\n',
    }
    snapshot = Snapshot('example/demo', 'a' * 40, list(files), files)
    report = dict(repository=snapshot.repository, commit=snapshot.commit, results=[],
                  setup_sources=setup_evidence.collect(snapshot, {}))
    assert selected('web/.env.example') and selected('api/.python-version')
    assert not selected('web/.env')

    def mock_provider(context, instructions):
        serialized = json.dumps(context)
        assert 'DATABASE_URL' in serialized and 'PUBLIC_MODE' in serialized
        assert 'secret-placeholder' not in serialized and 'example-mode' not in serialized and 'never-send-this' not in serialized
        assert 'example-server' not in serialized
        return 'test-model', ai.Review(findings=[], installation_guide={'steps': [], 'gaps': []})

    monkeypatch.setenv('REPOLENS_AI_PROVIDER', 'gemini')
    monkeypatch.setattr(ai, 'gemini_review', mock_provider)
    report['ai_review'] = ai.generate(report)
    steps = report['ai_review']['installation_guide']['steps']
    assert {step['stage'] for step in steps} == {'prerequisites', 'dependencies', 'configuration', 'launch', 'verification'}
    assert any('>=20' in step['instruction'] for step in steps)
    assert any('3.12' in step['title'] for step in steps)
    commands = {step['command']: step for step in steps if step['command']}
    assert commands['npm ci']['directory'] == 'web'
    assert commands['npm run dev']['origin'] == 'inferred'
    assert commands['python -m pip install -r requirements.txt']['directory'] == 'api'
    assert 'db, cache' in commands['docker compose up --build']['instruction']
    exported = markdown({**report, 'engine_version': 'test', 'policy_version': 'test', 'score': None,
                         'coverage': 100, 'possible_max': None, 'provisional': False, 'limitations': [],
                         'manifest': {'files_inspected': len(files), 'tree_complete': True, 'skipped': {}}})
    assert 'Working directory: web' in exported and 'This command is inferred' in exported


def test_install_steps_require_snapshot_sources_even_for_a_passing_report(monkeypatch):
    sha = 'a' * 40
    path = 'packages/web/README.md'
    snap = Snapshot('demo/web', sha, [path], {path: '# Installation\n$ npm ci\nAPI_KEY=test\n'})
    sources = setup_evidence.collect(snap, {})
    assert len(sources) == 1
    assert sources[0]['url'].endswith(f'{sha}/{path}#L2')
    assert sources[0]['command'] == 'npm ci'
    report = dict(repository='demo/web', commit=sha, setup_sources=sources, results=[])
    step = dict(title='Install packages', instruction='Install the locked dependencies.', source_index=0)
    def provider(url, **options):
        context = json.loads(options['json']['messages'][1]['content'])
        assert context['setup_sources'][0]['index'] == 0
        reply = {'findings': [], 'installation_guide': {'steps': [step], 'gaps': ['Runtime version undocumented.']}}
        return httpx.Response(200, request=httpx.Request('POST', url), json={'choices': [
            {'finish_reason': 'stop', 'message': {'content': json.dumps(reply)}}]})
    monkeypatch.setenv('OPENAI_API_KEY', 'test')
    monkeypatch.setattr(ai.httpx, 'post', provider)
    result = ai.generate(report)
    guide = result['installation_guide']
    assert guide['steps'][0]['source'] == path
    assert guide['steps'][0]['command'] == 'npm ci'
    assert guide['steps'][0]['line'] == 2
    step['source_index'] = 1
    with pytest.raises(ai.ReviewError, match='did not match'):
        ai.generate(report)


@pytest.mark.parametrize('first_failure', ['connection', 'unavailable'])
def test_gemini_native_review_retries_a_transient_failure(monkeypatch, first_failure):
    waits = []
    monkeypatch.setattr(ai, 'sleep', waits.append)
    monkeypatch.setenv('REPOLENS_AI_PROVIDER', 'gemini')
    monkeypatch.setenv('GEMINI_API_KEY', 'fixture-key')
    monkeypatch.setenv('GEMINI_MODEL', 'models/gemini-3.5-flash')
    attempts = []

    def provider(url, *, headers, json, timeout):
        attempts.append(url)
        assert url == 'https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash:generateContent'
        assert headers == {'x-goog-api-key': 'fixture-key'}
        config = json['generationConfig']
        assert config['responseMimeType'] == 'application/json'
        assert set(config['responseJsonSchema']['required']) == {'findings', 'installation_guide'}
        assert config['thinkingConfig']['thinkingLevel'] == 'MINIMAL'
        assert 'demo/native' in json['contents'][0]['parts'][0]['text']
        if len(attempts) == 1:
            if first_failure == 'connection':
                raise httpx.ConnectTimeout('fixture')
            return httpx.Response(503, request=httpx.Request('POST', url), headers={'Retry-After': '3'})
        findings_schema = config['responseJsonSchema']['properties']['findings']
        assert findings_schema['required'] == ['DOC01']
        parts = [{'thought': True, 'text': 'ignored'},
                 {'text': '{"findings":{"DOC01":{"explanation":"No README.","suggestion":"Add a README."}},'},
                 {'text': '"installation_guide":{"steps":[],"gaps":["No setup evidence."]}}'}]
        return httpx.Response(200, request=httpx.Request('POST', url),
                              json={'candidates': [{'finishReason': 'STOP', 'content': {'parts': parts}}]})

    monkeypatch.setattr(ai.httpx, 'post', provider)
    finding = dict(rule_id='DOC01', status='FAIL', title='README', confidence_reason='Missing',
                   recommendation='Document setup.', evidence=[])
    result = ai.generate(dict(repository='demo/native', commit='abc', results=[finding]))
    assert len(attempts) == 2
    assert waits == ([3] if first_failure == 'unavailable' else [])
    assert result['model'] == 'gemini-3.5-flash'
    assert result['findings'][0]['rule_id'] == 'DOC01'
    assert result['installation_guide']['gaps'] == ['No setup evidence.']


@pytest.mark.parametrize(('failure', 'message'), [
    (httpx.ReadTimeout('fixture'), 'Gemini took too long'),
    ((400, {'error': {'details': [{'reason': 'API_KEY_INVALID'}]}}), 'Gemini rejected the API key'),
    ((404, {}), 'GEMINI_MODEL'),
    ((429, {}), 'Gemini reached a usage limit'),
    ((200, {'candidates': [{'finishReason': 'MAX_TOKENS'}]}), 'incomplete'),
])
def test_gemini_reports_failures_without_repeating_generation(monkeypatch, failure, message):
    monkeypatch.setenv('REPOLENS_AI_PROVIDER', 'gemini')
    calls = []
    def provider(url, **options):
        calls.append(url)
        if isinstance(failure, Exception):
            raise failure
        status, body = failure
        return httpx.Response(status, request=httpx.Request('POST', url), json=body)

    monkeypatch.setattr(ai.httpx, 'post', provider)
    with pytest.raises(ai.ReviewError, match=message):
        ai.generate(dict(repository='demo/native', commit='abc', results=[]))
    assert len(calls) == 1


@pytest.mark.parametrize(('retry_after', 'response_time', 'calls_expected'), [
    (None, 1, 2),
    ('invalid', 1, 2),
    ('Thu, 01 Jan 1970 00:00:03 GMT', 1, 2),
    ('120', 1, 1),
    ('2', 68, 1),
])
def test_gemini_unavailable_preserves_manual_retry(monkeypatch, retry_after, response_time, calls_expected):
    monkeypatch.setenv('REPOLENS_AI_PROVIDER', 'gemini')
    calls, waits = [], []
    monkeypatch.setattr(ai, 'monotonic', lambda: sum(calls) + sum(waits))
    monkeypatch.setattr(ai, 'time', lambda: 0)
    monkeypatch.setattr(ai, 'sleep', waits.append)

    def provider(url, **options):
        calls.append(response_time)
        headers = {'Retry-After': retry_after} if retry_after else {}
        return httpx.Response(503, request=httpx.Request('POST', url), headers=headers)

    monkeypatch.setattr(ai.httpx, 'post', provider)
    with pytest.raises(ai.ReviewError, match='Gemini is temporarily unavailable .*Your scan is saved'):
        ai.generate(dict(repository='demo/native', commit='abc', results=[]))
    assert len(calls) == calls_expected
    assert len(waits) == calls_expected - 1
    if waits:
        if retry_after and retry_after.endswith('GMT'):
            assert waits == [3]
        else:
            assert 1 <= waits[0] <= 2
