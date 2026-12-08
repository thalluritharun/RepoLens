"""Bounded public GitHub acquisition; every file comes from the resolved tree."""
import base64
import io
import zipfile
import os
import re
import time
from urllib.parse import urlsplit, quote
import httpx
from .engine import Snapshot
from .ecosystems import selected, is_manifest, is_doc

class ScanError(Exception): pass

class ScanTimeout(ScanError): pass

class ArchiveTooLarge(ScanError): pass

class RestRateLimited(ScanError): pass

MAX_ARCHIVE_BYTES = 24 * 1024 * 1024
MAX_ARCHIVE_ENTRIES = 100_000

def candidate_key(path):
    return (0 if '/' not in path else 1 if is_manifest(path) else 2,
            path.count('/'), path.lower())

def decode_text(raw):
    content = raw.decode('utf-8-sig')
    if '\x00' in content:
        raise ScanError('Binary file is not inspected.')
    if content.startswith('version https://git-lfs.github.com/spec/'):
        raise ScanError('Git LFS pointer is not followed.')
    return content

def validate_url(url):
    try:
        parsed = urlsplit(url.strip())
        if parsed.scheme!='https' or parsed.netloc!='github.com' or parsed.query or parsed.fragment:
            raise ValueError()
        parts = parsed.path.strip('/').split('/')
        if len(parts)!=2: raise ValueError()
        owner, repo = parts
        repo = repo.removesuffix('.git')
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}',owner) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,100}',repo) or repo in {'.','..'}:
            raise ValueError()
        return owner+'/'+repo
    except ValueError:
        raise ScanError('Enter a public repository root URL such as https://github.com/owner/repository.') from None

class GitHub:
    def __init__(self, client=None, *, public_client=None):
        self.use_public_archive = client is None or public_client is not None
        self.public_client = public_client
        headers = {'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28','User-Agent':'RepoLens/0.1'}
        if os.getenv('GITHUB_TOKEN'): headers['Authorization']='Bearer '+os.environ['GITHUB_TOKEN']
        self.client = client or httpx.Client(base_url='https://api.github.com',headers=headers,timeout=20,follow_redirects=False)
        self.deadline = time.monotonic()+280

    def check_time(self):
        if time.monotonic()>=self.deadline: raise ScanTimeout('Scan time budget exceeded. Try a smaller repository.')

    def get(self,path,limit=8*1024*1024):
        for attempt in range(3):
            self.check_time()
            try:
                with self.client.stream('GET',path) as response:
                    if response.status_code in {403,429}:
                        if response.status_code == 429 or response.headers.get('x-ratelimit-remaining') == '0' or 'retry-after' in response.headers:
                            reset = response.headers.get('x-ratelimit-reset', '')
                            if reset.isdecimal() and len(reset) <= 12:
                                wait = max(1, int((int(reset) - time.time()) / 60) + 1)
                                raise RestRateLimited(f'GitHub REST quota exhausted. Try again in about {wait} minute(s).')
                            raise RestRateLimited('GitHub REST rate limit reached. Wait before retrying the audit.')
                        raise ScanError('GitHub denied REST access to this repository.')
                    if response.status_code in {404,409}: raise ScanError('Repository or commit is unavailable, private, or empty.')
                    if response.status_code in {301,302,307,308}: raise ScanError('Repository moved. Submit its current GitHub URL.')
                    if response.status_code>=500:
                        if attempt<2: time.sleep(attempt+1); continue
                        raise ScanError('GitHub is temporarily unavailable.')
                    response.raise_for_status()
                    data=bytearray()
                    for chunk in response.iter_bytes():
                        self.check_time()
                        data.extend(chunk)
                        if len(data)>limit: raise ScanError('GitHub response exceeds the acquisition limit.')
                    import json
                    return json.loads(data)
            except (httpx.HTTPError,ValueError) as exc:
                if attempt==2: raise ScanError('GitHub request failed; retry later.') from exc
                time.sleep(attempt+1)
        raise ScanError('GitHub request failed.')

    def snapshot(self, repository, progress=lambda stage: None):
        # Also enforce the app's URL contract when called outside the API.
        repository = validate_url('https://github.com/' + repository)
        if self.use_public_archive:
            try:
                if self.public_client is not None:
                    return self.archive_snapshot(repository, progress, self.public_client)
                # Separate client so the optional REST credential never reaches these hosts.
                with httpx.Client(timeout=20, follow_redirects=False, headers={'User-Agent': 'RepoLens/0.2'}) as client:
                    return self.archive_snapshot(repository, progress, client)
            except ArchiveTooLarge:
                # Use the bounded REST path for large repositories.
                return self.rest_snapshot(repository, progress)
        return self.rest_snapshot(repository, progress)

    def public_bytes(self, client, url, limit, *, archive=False):
        self.check_time()
        try:
            with client.stream('GET', url) as response:
                if response.status_code in {404, 410}:
                    raise ScanError('Public repository or commit unavailable. Check the URL and repository visibility.')
                if response.status_code in {403, 429}:
                    raise ScanError('GitHub is restricting public source downloads. Wait before retrying the audit.')
                if response.status_code != 200:
                    raise ScanError('GitHub did not return the public source snapshot. Check the repository URL and try again.')
                data = io.BytesIO()
                for chunk in response.iter_bytes(chunk_size=64 * 1024):
                    self.check_time()
                    if data.tell() + len(chunk) > limit:
                        if archive:
                            raise ArchiveTooLarge('Public source archive exceeds the download limit.')
                        raise ScanError('GitHub reference listing exceeds the acquisition limit.')
                    data.write(chunk)
                data.seek(0)
                return data
        except httpx.HTTPError as exc:
            raise ScanError('Could not download the public source from GitHub. Retry the audit.') from exc

    def archive_snapshot(self, repository, progress, client):
        progress('validating')
        refs = self.public_bytes(
            client, f'https://github.com/{repository}/info/refs?service=git-upload-pack', 2 * 1024 * 1024)
        # Git's smart HTTP advertisement uses four hex digits per packet length.
        sha = None
        try:
            while prefix := refs.read(4):
                size = int(prefix, 16)
                if size == 0:
                    continue
                if size < 4:
                    break
                packet = refs.read(size - 4)
                match = re.match(rb'^([0-9a-f]{40}) HEAD(?:\x00|\n|$)', packet)
                if len(packet) == size - 4 and match:
                    sha = match.group(1).decode('ascii')
                    break
        except ValueError:
            pass
        if not sha or sha == '0' * 40:
            raise ScanError('GitHub did not advertise a default commit. Check that the public repository is nonempty.')

        progress('fetching')
        data = self.public_bytes(client, f'https://codeload.github.com/{repository}/zip/{sha}',
                                 MAX_ARCHIVE_BYTES, archive=True)
        try:
            with zipfile.ZipFile(data) as archive:
                return self.inspect_archive(archive, repository, sha)
        except (zipfile.BadZipFile, NotImplementedError, RuntimeError) as exc:
            raise ScanError('GitHub returned an unreadable source archive. Retry the audit.') from exc

    def inspect_archive(self, archive, repository, sha):
        inventory = archive.infolist()
        if len(inventory) > MAX_ARCHIVE_ENTRIES:
            raise ArchiveTooLarge('Public source archive exceeds the inventory limit.')
        snapshot = Snapshot(repository, sha, [], {})
        candidates = {}
        for member in inventory:
            self.check_time()
            _, _, path = member.filename.partition('/')
            if member.is_dir() or not path:
                continue
            snapshot.paths.append(path)
            if path.rsplit('/', 1)[-1] in {'.gitattributes', '.gitmodules'}:
                # Archive rules may omit paths and submodule contents are not included.
                snapshot.tree_complete = False
            if selected(path):
                candidates[path] = member

        total = 0
        for index, path in enumerate(sorted(candidates, key=candidate_key)):
            self.check_time()
            member = candidates[path]
            if (member.external_attr >> 16) & 0o170000 == 0o120000:
                snapshot.skipped[path] = 'Symlink is not followed.'
            elif index >= 200 or member.file_size > 512 * 1024 or total + member.file_size > 10 * 1024 * 1024:
                snapshot.skipped[path] = 'File count or byte limit reached.'
            else:
                with archive.open(member) as source:
                    raw = source.read(512 * 1024 + 1)
                if len(raw) > 512 * 1024 or total + len(raw) > 10 * 1024 * 1024:
                    snapshot.skipped[path] = 'File byte limit exceeded.'
                    continue
                total += len(raw)
                try:
                    snapshot.files[path] = decode_text(raw)
                except (ScanError, UnicodeDecodeError) as exc:
                    snapshot.skipped[path] = str(exc)[:300]
        return snapshot

    def rest_snapshot(self,repository,progress):
        progress('validating')
        repo=self.get('/repos/'+repository)
        if repo.get('private'): raise ScanError('Only public repositories are supported.')
        commit=self.get('/repos/'+repository+'/commits/'+quote(repo['default_branch'],safe=''))
        sha=commit['sha']
        tree=self.get('/repos/'+repository+'/git/trees/'+commit['commit']['tree']['sha']+'?recursive=1')
        entries = [x for x in tree['tree'] if x['type'] in {'blob','commit'}]
        snapshot=Snapshot(repository,sha,[x['path'] for x in entries],{},tree_complete=not tree.get('truncated',False),blobs={e['path']:e['sha'] for e in entries})
        progress('fetching')
        total=0
        chosen=sorted([e for e in entries if selected(e['path'])],key=lambda item: candidate_key(item['path']))
        remaining_requests = 20
        for index,item in enumerate(chosen):
            path=item['path']
            snapshot.blobs[path]=item['sha']
            if item.get('mode') in {'120000','160000'}:
                snapshot.skipped[path]='Symlink or submodule is not followed.'; continue
            if index>=200 or item.get('size',0)>512*1024 or total+item.get('size',0)>10*1024*1024:
                snapshot.skipped[path]='File count or byte limit reached.'; continue
            if remaining_requests <= 0:
                snapshot.skipped[path] = 'REST fallback file request budget reached.'
                continue
            remaining_requests -= 1
            try:
                blob=self.get('/repos/'+repository+'/git/blobs/'+item['sha'],limit=750*1024)
                if blob.get('encoding')!='base64': raise ScanError('Unsupported blob encoding.')
                raw=base64.b64decode(blob['content'])
                if len(raw)>512*1024 or total+len(raw)>10*1024*1024: raise ScanError('File byte limit exceeded.')
                total+=len(raw)
                snapshot.files[path] = decode_text(raw)
            except (ScanError,UnicodeDecodeError,ValueError) as exc:
                snapshot.skipped[path]=str(exc)[:300]
                if isinstance(exc, (ScanTimeout, RestRateLimited)):
                    for remaining in chosen[index+1:]:
                        snapshot.skipped[remaining['path']] = str(exc)[:300]
                    break
        return snapshot
