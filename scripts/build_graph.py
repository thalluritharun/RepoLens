"""Reproducible graphify preparation/build. Uses graphifyy installed in this interpreter.

python scripts/build_graph.py prepare
# Have a graphify semantic agent process .graphify_uncached.txt into .graphify_chunk_01.json.
python scripts/build_graph.py build
# After inspecting .graphify_analysis.json, fill .graphify_labels.json and build again.

A failed/absent semantic extraction never overwrites the existing graph. --code-only is an
explicit fallback and leaves semantic caches untouched. Semantic token usage is unknown when
the session cannot expose measured usage; it is never represented as a zero-cost LLM run.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'graphify-out'
SPEC=Path.home()/'.codex/skills/graphify/references/extraction-spec.md'
EXCLUDES=['.venv/**','frontend/node_modules/**','frontend/.next/**','frontend/test-results/**',
          'frontend/playwright-report/**','**/package-lock.json','**/requirements.txt',
          '**/tsconfig.tsbuildinfo','**/next-env.d.ts','graphify-out/**','.git/**',
          '**/.pytest_cache/**','**/__pycache__/**','scripts/build_graph.py']

def write(name,data):
    (OUT/name).write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf-8')

def read(name):return json.loads((OUT/name).read_text(encoding='utf-8'))

def prepare():
    from graphify.detect import detect
    from graphify.extract import extract
    from graphify.cache import check_semantic_cache
    OUT.mkdir(exist_ok=True)
    (OUT/'.graphify_python').write_text(sys.executable,encoding='utf-8')
    (OUT/'.graphify_root').write_text(str(ROOT),encoding='utf-8')
    write('.graphify_build.json',{'excludes':EXCLUDES,'gitignore':True})
    d=detect(ROOT,extra_excludes=EXCLUDES,gitignore=True)
    write('.graphify_detect.json',d)
    print(f"Corpus: {d['total_files']} files; ~{d.get('total_words',0)} words")
    print({k:len(v) for k,v in d['files'].items() if v})
    if d.get('skipped_sensitive'):print('Sensitive files skipped:',d['skipped_sensitive'])
    if d['total_files']>500 or d.get('total_words',0)>2_000_000:
        raise SystemExit('Corpus exceeds skill threshold: review subfolder scope before extraction.')
    ast=extract([Path(f) for f in d['files'].get('code',[])],cache_root=ROOT,root=ROOT,parallel=False)
    write('.graphify_ast.json',ast)
    files=[f for k in ('document','paper','image') for f in d['files'].get(k,[])]
    n,e,h,u=check_semantic_cache(files,root=ROOT,prompt_file=SPEC)
    write('.graphify_cached.json',{'nodes':n,'edges':e,'hyperedges':h})
    (OUT/'.graphify_uncached.txt').write_text('\n'.join(u),encoding='utf-8')
    write('.graphify_source_hashes.json',{f:hashlib.sha256(Path(f).read_bytes()).hexdigest() for f in files})
    print(f"AST: {len(ast['nodes'])} nodes, {len(ast['edges'])} edges; semantic cache misses: {len(u)}")

def build(code_only=False):
    from graphify.build import build_from_json
    from graphify.cluster import cluster, score_all
    from graphify.analyze import god_nodes,surprising_connections,suggest_questions
    from graphify.report import generate
    from graphify.export import to_json,to_html
    from graphify.diagnostics import diagnose_extraction,format_diagnostic_report
    from graphify.detect import save_manifest
    from graphify.cache import save_semantic_cache
    from graphify.cli import _stamped_manifest_files
    d=read('.graphify_detect.json');ast=read('.graphify_ast.json')
    semantic={'nodes':[],'edges':[],'hyperedges':[]}
    coverage={};new={'nodes':[],'edges':[],'hyperedges':[]}
    sources=[f for k in ('document','paper','image') for f in d['files'].get(k,[])]
    uncached=[f for f in (OUT/'.graphify_uncached.txt').read_text(encoding='utf-8').splitlines() if f]
    if not code_only:
        cached=read('.graphify_cached.json')
        for key in semantic:semantic[key].extend(cached.get(key,[]))
        chunks=sorted(OUT.glob('.graphify_chunk_*.json'))
        if uncached and not chunks:raise SystemExit('Semantic extraction missing; existing graph preserved.')
        for path in chunks:
            chunk=json.loads(path.read_text(encoding='utf-8'))
            if not isinstance(chunk.get('nodes'),list) or not isinstance(chunk.get('edges'),list):
                raise SystemExit(f'Invalid semantic chunk {path.name}; existing graph preserved.')
            for src,lines in chunk.get('coverage',{}).items():
                actual=sum(1 for _ in Path(src).open(encoding='utf-8'))
                if int(lines)!=actual:raise SystemExit(f'Incomplete/stale semantic coverage for {src}: {lines}/{actual}')
                if src in chunk.get('source_hashes',{}) and hashlib.sha256(Path(src).read_bytes()).hexdigest()!=chunk['source_hashes'][src]:
                    raise SystemExit(f'Semantic source changed since extraction: {src}')
                coverage[src]=int(lines)
            for key in new:new[key].extend(chunk.get(key,[]))
        missing=set(uncached)-set(coverage)
        if missing:raise SystemExit('Missing semantic coverage: '+', '.join(sorted(missing)))
        for key in new:new[key]=[item for item in new[key] if item.get('source_file') in set(uncached)]
        for key in semantic:semantic[key].extend(new[key])
        for item in semantic['nodes']+semantic['edges']:item.setdefault('_origin','semantic')
    # Add only explicit document membership and literal source-path references.
    # These structural bridges keep documentation concepts connected to code without
    # pretending that semantic similarity is a verified implementation dependency.
    if not code_only:
        file_nodes={n.get('source_file'):n['id'] for n in ast['nodes']
                    if n.get('label')==Path(n.get('source_file','')).name}
        anchors={}
        for src in sources:
            rel=Path(src).relative_to(ROOT).as_posix()
            anchor=re.sub(r'\W','_',str(Path(rel).with_suffix('')).casefold())+'_document'
            anchors[src]=anchor
            semantic['nodes'].append({'id':anchor,'label':rel+' document','file_type':'document',
                                      'source_file':src,'source_location':'L1','_origin':'semantic'})
        for n in list(semantic['nodes']):
            src=n.get('source_file');anchor=anchors.get(src)
            if anchor and n['id']!=anchor:
                semantic['edges'].append({'source':anchor,'target':n['id'],'relation':'contains',
                                          'confidence':'EXTRACTED','confidence_score':1.0,'weight':1.0,
                                          'source_file':src,'source_location':n.get('source_location'),'_origin':'semantic'})
        for src,anchor in anchors.items():
            for number,line in enumerate(Path(src).read_text(encoding='utf-8').splitlines(),1):
                for path,node in file_nodes.items():
                    if path and path in line:
                        semantic['edges'].append({'source':anchor,'target':node,'relation':'references',
                                                  'confidence':'EXTRACTED','confidence_score':1.0,'weight':1.0,
                                                  'source_file':src,'source_location':f'L{number}','_origin':'semantic'})
    seen=set();nodes=[]
    for n in ast['nodes']+semantic['nodes']:
        if n['id'] not in seen:nodes.append(n);seen.add(n['id'])
    merged={'nodes':nodes,'edges':ast['edges']+semantic['edges'],'hyperedges':semantic['hyperedges'],
            'input_tokens':None,'output_tokens':None,'token_usage_status':'unavailable_from_session',
            'semantic_status':'skipped_explicit_code_only_fallback' if code_only else 'complete'}
    write('.graphify_extract.json',merged)
    G=build_from_json(merged,root=ROOT,directed=False)
    if not G.number_of_nodes():raise SystemExit('Empty graph; existing output preserved.')
    communities=cluster(G);cohesion=score_all(G,communities)
    labels={cid:f'Community {cid}' for cid in communities}
    if (OUT/'.graphify_labels.json').exists():
        stored=read('.graphify_labels.json')
        labels={cid:stored.get(str(cid),labels[cid]) for cid in communities}
    gods=god_nodes(G,top_n=4);surprises=surprising_connections(G,communities,top_n=3);questions=suggest_questions(G,communities,labels,top_n=3)
    if not to_json(G,communities,str(OUT/'graph.json'),community_labels=labels):
        raise SystemExit('Graph shrink guard blocked this build; existing report preserved.')
    diagnostic=diagnose_extraction(merged,root=ROOT,directed=False)
    write('diagnostics.json',diagnostic)
    print(format_diagnostic_report(diagnostic))
    write('.graphify_analysis.json',{'communities':communities,'cohesion':cohesion,'gods':gods,'surprises':surprises,'questions':questions,
                                   'community_members':{cid:[{'id':n,'label':G.nodes[n].get('label'),'source_file':G.nodes[n].get('source_file')} for n in ids] for cid,ids in communities.items()}})
    report=generate(G,communities,cohesion,labels,gods,surprises,d,{'input':0,'output':0},str(ROOT),suggested_questions=questions)
    report=re.sub(r'- Token cost:.*', '- Token cost: semantic/session token usage unavailable (not measured; not zero). AST extraction uses no LLM.',report)
    report+='\n## Coverage and provenance\n\n'
    report+=f"Structural extraction: {len(d['files'].get('code',[]))} source files. Semantic extraction: "+('SKIPPED due to runtime quota; documentation concepts are absent.\n' if code_only else f'{len(sources)} documents read completely.\n')
    report+='Original feature-list/analysis documents describe historical plans and may conflict with the current implementation. Source citations retain that distinction.\n'
    flags={k:v for k,v in diagnostic.items() if k in {'dangling_endpoint_edges','missing_endpoint_edges','self_loop_edges','undirected_same_endpoint_collapsed_edges'} and v}
    report+='\nRaw diagnostics include unmodeled imports such as standard-library and third-party modules; graphify adds external stub nodes during build. A self-reference can also arise from symbol-name collisions. These are extraction limitations, not evidence of runtime errors.\n'
    report+='\nGraph health warnings: '+(json.dumps(flags) if flags else 'none')+'.\n'
    report+='\n`graphify-out/` was written into the working tree; unless ignored, it will appear in Git status. Commit only outputs your team should share.\n'
    (OUT/'GRAPH_REPORT.md').write_text(report,encoding='utf-8')
    write('.graphify_labels.json',labels)
    if G.number_of_nodes()>5000:raise SystemExit('Graph exceeds 5,000 nodes; review before HTML generation.')
    to_html(G,communities,str(OUT/'graph.html'),community_labels=labels)
    if not code_only:
        save_semantic_cache(new['nodes'],new['edges'],new['hyperedges'],root=ROOT,allowed_source_files=uncached,prompt_file=SPEC)
    corpus=d['files']
    stamped=_stamped_manifest_files(corpus,merged,ROOT)
    clear=set(sources)-{f for values in stamped.values() for f in values}
    save_manifest(stamped,root=ROOT,scan_corpus={f for values in corpus.values() for f in values},clear_semantic=clear or None)
    previous=read('cost.json') if (OUT/'cost.json').exists() else {'runs':[]}
    previous['runs'].append({'date':datetime.now(timezone.utc).isoformat(),'files':d['total_files'],'input_tokens':None,'output_tokens':None,'semantic_status':merged['semantic_status']})
    previous.update(total_input_tokens=None,total_output_tokens=None,usage_status='unavailable_from_session_not_zero')
    write('cost.json',previous)
    if d.get('total_words',0)>5000:
        from graphify.benchmark import run_benchmark,print_benchmark
        benchmark=run_benchmark(str(OUT/'graph.json'),corpus_words=d['total_words'])
        write('benchmark.json',benchmark);print_benchmark(benchmark)
    print(f'Graph: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges, {len(communities)} communities')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['prepare','build'])
    parser.add_argument('--code-only',action='store_true')
    args=parser.parse_args()
    if args.action=='prepare':prepare()
    else:build(args.code_only)
