from contextlib import asynccontextmanager
import hashlib
import os
import secrets
import time
import uuid
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from .store import Session, Scan, init_db, serialize
from .jobs import redis, queue, enqueue, ACTIVE, generate_ai_review, AIReviewLimit
from .github import validate_url, ScanError
from .reports import markdown
from . import ai
import httpx
from redis.exceptions import LockError, RedisError

@asynccontextmanager
async def lifespan(app):
    init_db()
    yield

app=FastAPI(title='RepoLens',version='0.2.0',lifespan=lifespan,docs_url='/api/docs',openapi_url='/api/openapi.json')
COOKIE='repolens_session'
RETENTION=30*24*3600

@app.middleware('http')
async def session_and_origin(request:Request,call_next):
    if request.method in {'POST','DELETE','PUT','PATCH'}:
        origin=request.headers.get('origin')
        if (origin and origin!=os.getenv('APP_ORIGIN','http://localhost:3000')) or request.headers.get('sec-fetch-site')=='cross-site':
            return JSONResponse({'detail':'Cross-origin writes are not allowed.'},status_code=403)
    token=request.cookies.get(COOKIE,'')
    fresh=not (len(token)==64 and all(c in '0123456789abcdef' for c in token))
    if fresh: token=secrets.token_hex(32)
    request.state.owner=hashlib.sha256(token.encode()).hexdigest()
    response=await call_next(request)
    response.headers['Cache-Control']='no-store'
    response.headers['X-Content-Type-Options']='nosniff'
    if fresh:
        response.set_cookie(COOKIE,token,max_age=RETENTION,httponly=True,secure=os.getenv('COOKIE_SECURE','false').lower()=='true',samesite='strict')
    return response

from typing import Literal
from .store import AuditChoice

class Submission(BaseModel):
    mode: Literal["rules", "ai"] = "rules"
    url: str=Field(min_length=1,max_length=300)

@app.get('/api/health')
def health():
    try:
        with Session() as db: db.execute(text('SELECT 1'))
        redis.ping()
        return {'status':'ok'}
    except Exception: raise HTTPException(503,'Database or queue unavailable.') from None

def owned(db,scan_id,owner):
    scan=db.get(Scan,scan_id)
    if not scan or scan.owner!=owner or scan.created<time.time()-RETENTION: raise HTTPException(404,'Scan not found.')
    return scan

def allowance(key,limit):
    script="local n=redis.call('INCR',KEYS[1]); if n==1 then redis.call('EXPIRE',KEYS[1],3600) end; return n"
    if redis.eval(script,1,key)>limit: raise HTTPException(429,'Hourly submission limit reached. Try again later.')

@app.post('/api/scans',status_code=202)
def submit(body:Submission,request:Request):
    try: repository=validate_url(body.url)
    except ScanError as exc: raise HTTPException(422,str(exc)) from None
    owner=request.state.owner
    if body.mode == 'ai' and not ai.configured():
        raise HTTPException(503, 'AI mode needs a configured provider API key. Choose AI-free to continue.')
    try:
        # The same-origin Next proxy appends the client address; use its last forwarded
        # address instead of trusting a user-supplied first address. API is not exposed.
        forwarded=request.headers.get('x-forwarded-for','')
        address=forwarded.split(',')[-1].strip() or (request.client.host if request.client else 'unknown')
        ip=hashlib.sha256(address.encode()).hexdigest()
        with redis.lock('submit:'+owner,timeout=15,blocking_timeout=2):
            with Session() as db:
                if db.scalar(select(Scan.id).where(Scan.owner==owner,Scan.status.in_(ACTIVE))):
                    raise HTTPException(409,'You already have an active scan. Wait for it to finish.')
            allowance('rate:session:'+owner,10)
            allowance('rate:ip:'+ip,30)
            if queue.count>=100: raise HTTPException(503,'The scan queue is full. Try again shortly.')
            scan_id=str(uuid.uuid4())
            with Session.begin() as db:
                db.add(Scan(id=scan_id,owner=owner,repository=repository))
                db.flush()
                db.add(AuditChoice(scan_id=scan_id, mode=body.mode))
            try: enqueue(scan_id)
            except Exception:
                # Maintenance retries persisted queued scans; the accepted ID stays valid.
                with Session.begin() as db:
                    scan=db.get(Scan,scan_id)
                    if scan: scan.error='Waiting for queue recovery.'
            return {'id':scan_id,'status':'queued'}
    except HTTPException: raise
    except Exception: raise HTTPException(503,'The scan service is temporarily unavailable.') from None

@app.get('/api/scans')
def history(request:Request):
    with Session() as db:
        scans=db.scalars(select(Scan).where(Scan.owner==request.state.owner,Scan.created>=time.time()-RETENTION).order_by(Scan.created.desc()).limit(100))
        return [serialize(s) for s in scans]

@app.get('/api/scans/{scan_id}')
def detail(scan_id:str,request:Request):
    with Session() as db: return serialize(owned(db,scan_id,request.state.owner),True)

@app.delete('/api/scans/{scan_id}',status_code=204)
def delete(scan_id:str,request:Request):
    with Session.begin() as db:
        db.delete(owned(db,scan_id,request.state.owner))
    return Response(status_code=204)

@app.get('/api/scans/{scan_id}/export')
def export(scan_id:str,request:Request,format:str='json'):
    if format not in {'json','markdown'}: raise HTTPException(422,'Choose json or markdown.')
    with Session() as db:
        scan=owned(db,scan_id,request.state.owner)
        if not scan.report: raise HTTPException(409,'Report is not ready.')
        report=scan.report
    headers={'Content-Disposition':f'attachment; filename="repolens-{scan_id}.{"json" if format=="json" else "md"}"'}
    return JSONResponse(report,headers=headers) if format=='json' else Response(markdown(report),media_type='text/markdown',headers=headers)


@app.get("/api/methodology")
def get_methodology():
    from .methodology import methodology
    return methodology()


@app.get('/api/ai/status')
def ai_status():
    return {'available': ai.configured()}


@app.post('/api/scans/{scan_id}/ai')
def review_scan(scan_id: str, request: Request):
    owner = request.state.owner
    try:
        with redis.lock('ai:' + scan_id, timeout=120, blocking_timeout=0):
            with Session() as db:
                scan = owned(db, scan_id, owner)
                if not scan.report:
                    raise HTTPException(409, 'The audit report is still being built.')
                report = scan.report
                if 'ai_review' in report:
                    return report['ai_review']
            if not ai.configured():
                raise HTTPException(503, 'AI review needs a server-side provider API key.')
            try:
                review = generate_ai_review(report, owner)
            except AIReviewLimit as exc:
                raise HTTPException(429, str(exc)) from None
            except ai.ReviewError as exc:
                raise HTTPException(502, str(exc)) from None
            with Session.begin() as db:
                scan = owned(db, scan_id, owner)
                updated_report = {**scan.report, 'ai_review': review}
                updated_report.pop('ai_error', None)
                scan.report = updated_report
            return review
    except LockError:
        raise HTTPException(409, 'An AI review is already running for this report.') from None
    except RedisError:
        raise HTTPException(503, 'The AI review service is temporarily unavailable.') from None
