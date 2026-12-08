"""Recover lost queued jobs, expire stalled scans, and enforce report retention."""
import logging
import time
from rq.job import Job
from rq.exceptions import NoSuchJobError
from sqlalchemy import select, delete
from .store import Session, Scan, init_db
from .jobs import redis, enqueue, ACTIVE, queue

logging.basicConfig(level=logging.INFO)
log=logging.getLogger(__name__)

def tick():
    now=time.time()
    with Session.begin() as db:
        db.execute(delete(Scan).where(Scan.created<now-30*86400))
        scans=list(db.scalars(select(Scan).where(Scan.status.in_(ACTIVE))))
        retry=[]
        for scan in scans:
            if scan.status!='queued' and scan.updated<now-360:
                scan.status='timed_out'; scan.error='Worker stopped responding or exceeded its deadline.'; scan.updated=now
            elif scan.status=='queued' and scan.updated<now-45:
                try:
                    job=Job.fetch(f'{scan.id}-{scan.attempts}',connection=redis)
                    state=job.get_status()
                    missing=state not in {'queued','started','scheduled','deferred'}
                except NoSuchJobError: missing=True
                if scan.created<now-600 or (missing and scan.attempts>=3):
                    scan.status='failed'; scan.error='The worker could not process this scan. Retry after checking worker health.'; scan.updated=now
                elif missing: retry.append(scan.id)
    for scan_id in retry: enqueue(scan_id)
    log.info('queue_depth=%s recovered=%s',queue.count,len(retry))

if __name__=='__main__':
    init_db()
    while True:
        try: tick()
        except Exception: log.exception('maintenance_failed')
        time.sleep(30)
