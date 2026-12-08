import logging
import os
import time
from redis import Redis
from rq import Queue
from sqlalchemy import update
from . import ai, setup_evidence
from .store import Session, Scan, AuditChoice
from .github import GitHub, ScanError, ScanTimeout
from .engine import analyze

log=logging.getLogger(__name__)
ACTIVE={'queued','validating','fetching','analyzing','reporting'}
redis=Redis.from_url(os.getenv('REDIS_URL','redis://localhost:6379/0'))
queue=Queue('scans',connection=redis)

class AIReviewLimit(ai.ReviewError):
    pass


def generate_ai_review(report, owner):
    # Both entry points share a fixed hourly window. Reserve both slots atomically.
    hour = int(time.time()) // 3600
    keys = (f'ai-review:{hour}:session:{owner}', f'ai-review:{hour}:global')
    reserve = """
    if tonumber(redis.call('GET', KEYS[1]) or '0') >= 4 then return 0 end
    if tonumber(redis.call('GET', KEYS[2]) or '0') >= 30 then return -1 end
    for _, key in ipairs(KEYS) do
        if redis.call('INCR', key) == 1 then redis.call('EXPIRE', key, 7200) end
    end
    return 1
    """
    slot = redis.eval(reserve, 2, *keys)
    if slot != 1:
        scope = 'This browser has used its 4 reviews' if slot == 0 else 'RepoLens has used its 30 shared reviews'
        minutes = (3600 - int(time.time()) % 3600 + 59) // 60
        raise AIReviewLimit(f'{scope} for this hour. Try again in about {minutes} minute(s).')
    try:
        return ai.generate(report)
    except ai.ReviewError:
        refund = """
        for _, key in ipairs(KEYS) do
            if tonumber(redis.call('GET', key) or '0') > 0 then redis.call('DECR', key) end
        end
        return 1
        """
        redis.eval(refund, 2, *keys)
        raise


def enqueue(scan_id):
    # Unique attempt IDs let reconciliation recover an expired/lost queue entry.
    with Session.begin() as db:
        scan=db.get(Scan,scan_id)
        if not scan or scan.status!='queued': return
        scan.attempts+=1
        scan.updated=time.time()
        attempt=scan.attempts
    queue.enqueue(run_scan,scan_id,job_id=f'{scan_id}-{attempt}',job_timeout=390,result_ttl=3600,failure_ttl=3600)

def set_state(scan_id,state,**values):
    with Session.begin() as db:
        db.execute(update(Scan).where(Scan.id==scan_id,Scan.status.in_(ACTIVE)).values(status=state,updated=time.time(),**values))

def run_scan(scan_id):
    with Session.begin() as db:
        claim=db.execute(update(Scan).where(Scan.id==scan_id,Scan.status=='queued').values(status='validating',updated=time.time(),error=None))
        if not claim.rowcount: return
        scan = db.get(Scan, scan_id)
        repository, owner = scan.repository, scan.owner
        choice = db.get(AuditChoice, scan_id)
        mode = choice.mode if choice else 'rules' 
    github=GitHub()
    try:
        snapshot=github.snapshot(repository,lambda state:set_state(scan_id,state))
        set_state(scan_id,'analyzing')
        report=analyze(snapshot)
        set_state(scan_id,'reporting')
        report['mode'] = mode
        if mode == 'ai':
            report['setup_sources'] = setup_evidence.collect(snapshot, report)
            try:
                report['ai_review'] = generate_ai_review(report, owner)
            except ai.ReviewError as exc:
                report['ai_error'] = str(exc)
        partial=bool(snapshot.skipped) or not snapshot.tree_complete or any(r['status']=='UNKNOWN' for r in report['results'])
        set_state(scan_id,'partial' if partial else 'completed',report=report)
        log.info('scan_complete id=%s coverage=%s',scan_id,report['coverage'])
    except ScanTimeout as exc: set_state(scan_id,'timed_out',error=str(exc))
    except ScanError as exc: set_state(scan_id,'failed',error=str(exc))
    except Exception:
        log.exception('scan_failed id=%s',scan_id)
        set_state(scan_id,'failed',error='An internal scan error occurred. Retry the scan.')
    finally: github.client.close()
