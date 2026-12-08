"""Live Docker/GitHub smoke check. Creates then deletes its own scan."""
import time
import sys
import json
import httpx

base='http://localhost:3000'
with httpx.Client(base_url=base,timeout=30) as client:
    assert client.get('/').status_code==200
    assert client.get('/api/health').json()['status']=='ok'
    result=client.post('/api/scans',json={'url':(sys.argv[1] if len(sys.argv)>1 else 'https://github.com/pypa/sampleproject')})
    result.raise_for_status()
    scan_id=result.json()['id']
    print('Submitted real GitHub scan:',scan_id,flush=True)
    try:
        for attempt in range(180):
            scan=client.get('/api/scans/'+scan_id).json()
            if scan['status'] not in {'queued','validating','fetching','analyzing','reporting'}:break
            if attempt%10==0:print('Stage:',scan['status'],flush=True)
            time.sleep(2)
        assert scan['status'] in {'completed','partial'},scan
        report=scan['report']
        assert len(report['commit'])==40 and len(report['results'])==18
        exported=client.get('/api/scans/'+scan_id+'/export').json()
        assert exported==report
        md=client.get('/api/scans/'+scan_id+'/export?format=markdown')
        assert md.status_code==200 and report['commit'] in md.text
        with httpx.Client(base_url=base) as stranger:
            assert stranger.get('/api/scans/'+scan_id).status_code==404
            assert stranger.get('/api/scans/'+scan_id+'/export').status_code==404
        print(json.dumps({'repository':report['repository'],'profile':report.get('profile',{}).get('ecosystems'),'status':scan['status'],'score':report['score'],'coverage':report['coverage'],'commit':report['commit'],'files':report['manifest']['files_inspected'],'checks':len(report['results']),'export_matches':True,'session_isolation':True}),flush=True)
    finally:
        deleted=client.delete('/api/scans/'+scan_id)
        assert deleted.status_code==204
        assert client.get('/api/scans/'+scan_id).status_code==404
        print('Smoke scan deleted; no synthetic user history left behind.',flush=True)
