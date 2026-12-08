import base64
import httpx
import pytest
from repolens.github import GitHub, validate_url, ScanError
from repolens.engine import analyze

@pytest.mark.parametrize('url',['http://github.com/a/b','https://evil.test/a/b','https://github.com/a/b/tree/main','https://github.com/a/b?x=y','https://github.com@evil.test/a/b','https://github.com/a/..','https://github.com:443/a/b','file:///tmp/test'])
def test_url_rejected(url):
    with pytest.raises(ScanError): validate_url(url)

def test_url_normalization(): assert validate_url('https://github.com/owner/repo.git/')=='owner/repo'

def test_commit_pinned_bounded_fetch_and_unknown():
    seen=[]
    def handler(req):
        path=req.url.path; seen.append(path)
        if path=='/repos/o/r': data={'default_branch':'main','private':False}
        elif path.endswith('/commits/main'): data={'sha':'a'*40,'commit':{'tree':{'sha':'tree-sha'}}}
        elif '/git/trees/' in path: data={'truncated':True,'tree':[{'type':'blob','path':'train.py','sha':'py-sha','mode':'100644','size':3},{'type':'blob','path':'README.md','sha':'readme-sha','mode':'100644','size':600000},{'type':'blob','path':'requirements.txt','sha':'dep-sha','mode':'100644','size':10}]}
        else: data={'encoding':'base64','content':base64.b64encode(b'numpy==2.0').decode()}
        return httpx.Response(200,json=data)
    gh=GitHub(httpx.Client(base_url='https://api.github.com',transport=httpx.MockTransport(handler)))
    snapshot=gh.snapshot('o/r')
    assert snapshot.commit=='a'*40 and not snapshot.tree_complete
    assert 'README.md' in snapshot.skipped
    assert '/repos/o/r/git/blobs/dep-sha' in seen
    assert not any('/contents/' in p for p in seen)
    result=analyze(snapshot)
    assert next(r for r in result['results'] if r['rule_id']=='DOC01')['status']=='UNKNOWN'

@pytest.mark.parametrize('status',[301,403,404,409,429])
def test_github_errors_are_actionable(status):
    gh=GitHub(httpx.Client(base_url='https://api.github.com',transport=httpx.MockTransport(lambda r:httpx.Response(status))))
    with pytest.raises(ScanError): gh.get('/repos/o/r')

def test_deadline():
    gh=GitHub();gh.deadline=0
    with pytest.raises(ScanError,match='time budget'):gh.get('/repos/o/r')
    gh.client.close()


def test_public_archive_fetch_works_without_rest_quota():
    import io
    import zipfile

    sha = 'a' * 40
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, 'w') as zipped:
        zipped.writestr('repo/README.md', '# Overview\nA JavaScript project')
        zipped.writestr('repo/package.json', '{"dependencies":{"example":"1.0.0"}}')
        zipped.writestr('repo/src/index.js', '')
        link = zipfile.ZipInfo('repo/docs/link.md')
        link.create_system = 3
        link.external_attr = 0o120777 << 16
        zipped.writestr(link, '../README.md')

    def packet(payload):
        return f'{len(payload) + 4:04x}'.encode() + payload

    hosts = []
    def public_fetch(request):
        hosts.append(request.url.host)
        assert 'authorization' not in request.headers
        if request.url.host == 'github.com':
            assert request.url.params['service'] == 'git-upload-pack'
            return httpx.Response(200, content=packet(b'# service=git-upload-pack\n') +
                                  b'0000' + packet(sha.encode() + b' HEAD\x00thin-pack\n') + b'0000')
        assert request.url.path == f'/o/r/zip/{sha}'
        return httpx.Response(200, content=archive.getvalue())

    with httpx.Client(transport=httpx.MockTransport(public_fetch)) as public:
        with httpx.Client(transport=httpx.MockTransport(lambda _: pytest.fail('Unexpected REST request'))) as rest:
            snapshot = GitHub(rest, public_client=public).snapshot('o/r')

    assert hosts == ['github.com', 'codeload.github.com']
    assert snapshot.commit == sha
    assert 'src/index.js' in snapshot.paths and 'src/index.js' not in snapshot.files
    assert 'Symlink' in snapshot.skipped['docs/link.md']
    assert analyze(snapshot)['profile']['ecosystems'] == ['JavaScript/TypeScript']
