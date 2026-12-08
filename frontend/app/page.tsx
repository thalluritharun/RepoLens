"use client";
import {useEffect,useState} from 'react';
import {FindingsChart, InstallationGuide, LibrarySearch} from './ReportDashboard';
import Methodology from './Methodology';
import {Aperture,GitFork,PanelsTopLeft,Archive,ShieldEllipsis,Fingerprint,ArrowDownToLine,ExternalLink,Check,AlertTriangle,HelpCircle,X,LoaderCircle,Trash2,NotebookTabs,ChevronDown} from 'lucide-react';
import {WaterRippleButton} from '../components/ui/waterripplebutton';
import type {AuditReport as Report,AiReview} from './audit-types';
import AiReportDialog from './AiReportDialog';
import ThemeToggle from './ThemeToggle';
type Scan={id:string;repository:string;status:string;created:number;error:string|null;score:number|null;report?:Report|null};
const beginner:Record<string,[string,string]>={
  "DOC01": [
    "Does the project have a README?",
    "No nonempty README was found at the top level."
  ],
  "DOC02": [
    "Is the project purpose explained?",
    "The scan did not find a clear overview or description of what the project does."
  ],
  "DOC03": [
    "Are setup steps documented?",
    "The scanned docs did not show a recognized setup section or installation command."
  ],
  "ENV01": [
    "Are dependencies or build tools listed?",
    "The scan found no readable dependency list or build setup file."
  ],
  "ENV02": [
    "Are dependency versions specified?",
    "At least one dependency is listed without a recognizable version constraint."
  ],
  "ENV03": [
    "Can someone install the same versions?",
    "At least one project lacks a local lockfile and does not pin every direct dependency."
  ],
  "RUN01": [
    "Is there a command to run the project?",
    "The scan found no recognized run or build command in the docs."
  ],
  "RUN02": [
    "Does the run command point to something real?",
    "The scan could not match the documented command to a script, task, or build target."
  ],
  "RUN03": [
    "Is the expected output described?",
    "The docs did not show what the project should produce when it runs."
  ],
  "DATA01": [
    "Is the data source listed?",
    "The scan found no dataset link, DOI, or dataset identifier in the docs."
  ],
  "DATA02": [
    "Do the docs say how to get the data?",
    "The scan found no instructions to download, obtain, or generate the dataset."
  ],
  "DATA03": [
    "Do the docs say how to prepare the data?",
    "The scan found no instructions for preparing or splitting the data."
  ],
  "TEST01": [
    "Are there test files?",
    "No recognized test or specification files were found."
  ],
  "TEST02": [
    "Is there a command to run the tests?",
    "The docs did not show a recognized test or validation command."
  ],
  "TEST03": [
    "Do the docs say what a good result looks like?",
    "No expected metric, tolerance, or acceptance criterion was found."
  ],
  "TRACE01": [
    "Is there a license?",
    "The scan found no nonempty license or copying file."
  ],
  "TRACE02": [
    "Does the project say who to credit?",
    "The scan found no readable citation, contributor, or author information."
  ],
  "TRACE03": [
    "Are changes between versions documented?",
    "The scan found no readable changelog, release notes, or documented version."
  ]
};
const stages=['queued','validating','fetching','analyzing','reporting'];
const labels:Record<string,string>={queued:'Submitted',validating:'Validating repository',fetching:'Fetching files',analyzing:'Running checks',reporting:'Generating report',completed:'Completed',partial:'Partial report',failed:'Failed',timed_out:'Timed out'};
async function api(path:string,init?:RequestInit){const r=await fetch('/api'+path,{...init,headers:{'Content-Type':'application/json',...init?.headers}});if(!r.ok){const d=await r.json().catch(()=>({}));throw new Error(typeof d.detail==='string'?d.detail:'The request could not be completed.')}return r.status===204?null:r.json()}
export default function Home(){
 const[url,setUrl]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const[history,setHistory]=useState<Scan[]>([]),[selected,setSelected]=useState<string|null>(null),[scan,setScan]=useState<Scan|null>(null);
 const[filter,setFilter]=useState('All checks'),[category,setCategory]=useState('All categories'),[method,setMethod]=useState(false),[ready,setReady]=useState(false),[historyOpen,setHistoryOpen]=useState(false);
 const[deleting,setDeleting]=useState<string|null>(null);
 const [libraryQuery,setLibraryQuery]=useState('');
 const libraryRows=history.filter(row=>row.repository.toLowerCase().includes(libraryQuery.trim().toLowerCase()));
 const [mode,setMode]=useState<'rules'|'ai'>('rules');
 const [readerId,setReaderId]=useState<string|null>(null);
 const [aiAvailable,setAiAvailable]=useState(false);
 const [aiPendingId,setAiPendingId]=useState<string|null>(null);
 const [aiError,setAiError]=useState<{id:string;message:string}|null>(null);
 useEffect(()=>{
  api('/ai/status').then(data=>{if(data?.available===true){setAiAvailable(true);setMode('ai')}}).catch(()=>{});
 },[]);
 const report=scan?.report,active=scan?stages.includes(scan.status):false;
 const reviewPending=aiPendingId!==null&&aiPendingId===scan?.id;
 const reviewError=aiError&&aiError.id===scan?.id?aiError.message:report?.ai_error;
 async function refresh(){const data=await api('/scans');setHistory(data);return data as Scan[]}
 useEffect(()=>{let cancelled=false;api('/scans').then((data:Scan[])=>{if(cancelled)return;setHistory(data);const current=data.find(s=>stages.includes(s.status));if(current)setSelected(current.id);setReady(true)}).catch(e=>{if(!cancelled)setError(e.message)});return()=>{cancelled=true}},[]);
 useEffect(()=>{if(!selected){setScan(null);return}let cancelled=false,timer:ReturnType<typeof setTimeout>,failures=0;setScan(null);setFilter('All checks');setCategory('All categories');async function poll(){try{const data:Scan=await api('/scans/'+selected);if(cancelled)return;setScan(data);setError('');failures=0;if(stages.includes(data.status))timer=setTimeout(poll,2000);else await refresh()}catch(e){if(cancelled)return;setError((e as Error).message);if(++failures<5)timer=setTimeout(poll,5000)}}poll();return()=>{cancelled=true;clearTimeout(timer)}},[selected]);

 async function submit(e:React.FormEvent){e.preventDefault();setError('');setBusy(true);try{const d=await api('/scans',{method:'POST',body:JSON.stringify({url,mode})});setSelected(d.id);await refresh()}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
 async function remove(target:Scan){
  if(deleting||!window.confirm('Delete the scan for '+target.repository+' from this browser history?'))return;
  setDeleting(target.id);
  setError('');
  try{
   await api('/scans/'+target.id,{method:'DELETE'});
   setHistory(current=>current.filter(item=>item.id!==target.id));
   setSelected(current=>current===target.id?null:current);
  }catch(e){setError((e as Error).message)}
  finally{setDeleting(null)}
 }
 async function generateReview(id:string){
  setAiPendingId(id);
  setAiError(null);
  try{
   const review:AiReview=await api('/scans/'+id+'/ai',{method:'POST'});
   setScan(current=>current?.id===id&&current.report
    ? {...current,report:{...current.report,ai_review:review,ai_error:undefined}} : current);
  }catch(e){setAiError({id,message:(e as Error).message})}
  finally{setAiPendingId(null)}
 }
 async function download(format:string){try{const r=await fetch(`/api/scans/${selected}/export?format=${format}`);if(!r.ok)throw new Error('Export is not available.');const u=URL.createObjectURL(await r.blob()),a=document.createElement('a');a.href=u;a.download=`repolens-${report?.commit.slice(0,7)}.${format==='json'?'json':'md'}`;a.click();URL.revokeObjectURL(u)}catch(e){setError((e as Error).message)}}
 const issues=report?.results.filter(r=>r.status==='FAIL').length||0,unknown=report?.results.filter(r=>r.status==='UNKNOWN').length||0;
 const priorities=(report?.ai_review?.findings??[])
  .map(note=>({note,check:report?.results.find(result=>result.rule_id===note.rule_id)}))
  .filter(entry=>entry.check?.status==='FAIL')
  .sort((a,b)=>(b.check?.weight??0)-(a.check?.weight??0))
  .slice(0,3);
 const findings=report?.results.filter(r=>(category==='All categories'||r.category===category)&&(filter==='All checks'||r.status===({'Issues':'FAIL','Passed':'PASS','Unknown':'UNKNOWN','Not applicable':'NOT_APPLICABLE'} as Record<string,string>)[filter]));
 return <div className="shell"><aside className="sidebar"><a className="brand" href="/"><img className="brand-symbol" src="/brand/repolens-mark.png" width="40" height="40" alt=""/>RepoLens</a><div className="workspace-label">WORKSPACE</div><nav aria-label="Main navigation"><WaterRippleButton shape="rounded" className="water-nav" aria-current={!historyOpen?'page':undefined} onClick={()=>setHistoryOpen(false)}><PanelsTopLeft size={19}/>Repository audit</WaterRippleButton><WaterRippleButton shape="rounded" className="water-nav" aria-current={historyOpen?'page':undefined} onClick={()=>setHistoryOpen(true)}><Archive size={19}/>Scan history <span className="nav-count">{history.length}</span></WaterRippleButton><WaterRippleButton shape="rounded" className="water-nav" onClick={()=>setMethod(true)}><NotebookTabs size={19}/>Methodology</WaterRippleButton></nav><div className="sidebar-history"><div className="workspace-label">REPORT LIBRARY</div>{history.slice(0,5).map(h=><button key={h.id} className={'recent '+(selected===h.id?'current':'')} onClick={()=>{setSelected(h.id);setHistoryOpen(false)}}><GitFork size={15}/><span>{h.repository.split('/')[1]}<small>{labels[h.status]}</small></span><b>{h.score??'N/A'}</b></button>)}{!history.length&&<p>Your scans will appear here.</p>}</div><div className="privacy-card"><ShieldEllipsis size={22}/><strong>Static analysis</strong><p>Read-only analysis. No repository code is executed.</p></div><div className="session"><span className="avatar"><Fingerprint size={18} aria-hidden="true"/></span><div>Your workspace<small>Private browser session</small></div></div></aside>
 <div className="main-shell"><header className="topbar"><span>Workspace <span className="slash">/</span> <b>{historyOpen?'Scan history':'Repository audit'}</b></span><div className="topbar-actions"><span className="mode"><GitFork size={15}/>Public GitHub</span><ThemeToggle/></div></header><main><div className={"page-heading "+(!historyOpen&&!selected?"review-hero":"")}><div>{!historyOpen&&!selected&&<span className="hero-kicker">AI repository reports</span>}<h1>{historyOpen?'Scan history':selected?'Repository audit':'Your repository, explained.'}</h1><p>{historyOpen?'Revisit reports from this browser. History is private to your session.':'Get an AI report with the fixes that matter and an installation guide sourced from your repository.'}</p></div><WaterRippleButton shape="rounded" className="water-small" onClick={()=>setMethod(true)}><NotebookTabs size={17}/>How scoring works</WaterRippleButton>{!selected&&!historyOpen&&<div className="hero-signature" aria-hidden="true"><img src="/brand/repolens-logo.webp" width="480" height="419" alt=""/></div>}</div>
 {error&&<div className="error" role="alert"><AlertTriangle size={18}/>{error}{!ready&&<button className="text-button" onClick={()=>{refresh().then(()=>{setReady(true);setError('')}).catch(e=>setError(e.message))}}>Retry connection</button>}<button aria-label="Dismiss error" onClick={()=>setError('')}><X size={16}/></button></div>}
 {historyOpen?<section className="panel history-panel"><div className="panel-heading"><h2>Scan history</h2><span>{history.length} scans</span></div><LibrarySearch query={libraryQuery} onChange={setLibraryQuery}/>{history.length>0&&!libraryRows.length&&<p className="empty-copy">No reports match your search.</p>}{!history.length?<p className="empty-copy">No scans yet. Submit your first repository from Repository audit.</p>:libraryRows.map(h=><div className="history-row" key={h.id}><GitFork size={22}/><button onClick={()=>{setSelected(h.id);setHistoryOpen(false)}}><strong>{h.repository}</strong><small>{new Date(h.created*1000).toLocaleString()}  /  {labels[h.status]}</small></button><b>{h.score??'N/A'}<small> / 100</small></b><button className="icon-button" aria-label={'Delete scan '+h.repository} disabled={deleting!==null} onClick={()=>remove(h)}><Trash2 size={18}/></button></div>)}<p className="fine-print">Clearing this browser's session cookie removes your access to this history. Reports expire after 30 days.</p></section>:<>
 {report&&<button className="text-button new-report" onClick={()=>{setSelected(null);setScan(null);setUrl('')}}><Aperture size={16}/>New report</button>}
 {!report&&<section className="scan-box"><h2>New report</h2><div className="scan-label"><label htmlFor="repo-url">GitHub repository URL</label><span><GitFork size={14}/>Public GitHub / Any language</span></div><fieldset className="audit-mode" disabled={busy||active}><legend>Audit mode</legend>
 <label><input type="radio" checked={mode==='rules'} onChange={()=>setMode('rules')} name="audit-mode"/> Rule-based (AI-free)</label>
 <label><input type="radio" checked={mode==='ai'} onChange={()=>setMode('ai')} disabled={!aiAvailable} name="audit-mode"/> AI-assisted</label>
 <p>{mode==='ai'?'The configured AI provider receives findings and short setup excerpts to write your report and installation guide.':'Runs the 18 checks without sending findings to an AI provider.'}</p></fieldset><form onSubmit={submit}><div className="url-input"><GitFork size={21}/><input id="repo-url" required type="url" placeholder="https://github.com/owner/repository" value={url} onChange={e=>setUrl(e.target.value)} autoComplete="off" maxLength={300}/></div><WaterRippleButton type="submit" className="water-action" disabled={busy||active||!ready}>{busy?<LoaderCircle className="spin" size={18}/>:<Aperture size={18}/>} {busy?'Submitting...':active?'Scan in progress':mode==='ai'?'Run AI-assisted audit':'Audit repository'}</WaterRippleButton></form><div className="scan-foot"><span><ShieldEllipsis size={14}/>RepoLens reads public files and runs no repository code.</span><span>18 checks across 6 categories</span></div></section>}
 {active&&<section className="panel progress-panel" aria-live="polite"><div className="panel-heading"><h2><LoaderCircle className="spin" size={19}/>Inspecting {scan?.repository}</h2><span>{labels[scan!.status]}</span></div><ol className="stages">{stages.map((s,i)=><li className={i<=stages.indexOf(scan!.status)?'done':''} key={s}><span>{i<stages.indexOf(scan!.status)?<Check size={13}/>:i+1}</span>{labels[s]}</li>)}</ol><p className="fine-print">Fetching a fixed commit and checking selected files. Unavailable files are reported as unknown.</p></section>}
 {scan&&!active&&!report&&<section className="panel empty-state"><AlertTriangle size={30}/><h2>{labels[scan.status]}</h2><p>{scan.error||'No report is available for this scan.'}</p><button className="text-button" onClick={()=>setUrl('https://github.com/'+scan.repository)}>Use this repository again</button><button className="text-button" disabled={deleting!==null} onClick={()=>remove(scan)}><Trash2 size={16}/>Delete scan</button></section>}
 {!scan&&!selected&&history.length>0&&<section className="library-preview">
  <div className="library-preview-head"><h2>Recent reports</h2><button className="text-button" onClick={()=>setHistoryOpen(true)}>View library</button></div>
  {history.slice(0,3).map(item=><button key={item.id} className="preview-row" onClick={()=>setSelected(item.id)}>
   <GitFork size={18}/><strong>{item.repository}</strong><small>{labels[item.status]}</small><b>{item.score??'N/A'}</b>
  </button>)}
 </section>}
 {!scan&&!selected&&<section className="panel start-panel">
  <div className="panel-heading"><h2>Inside your report</h2></div>
  <div className="overview-grid">
   {[
    ['Priority fixes','AI explains the highest-weight failed checks and suggests what to change first.'],
    ['Installation guide','Get setup steps from the docs and project configuration, including requirements the README leaves out.'],
    ['Evidence by check','Inspect all 18 outcomes and jump to the files behind them.'],
   ].map(([name,description])=><article key={name}><h3>{name}</h3><p>{description}</p></article>)}
  </div>
 </section>}
 {selected&&!scan&&!error&&<div className="loading" aria-live="polite"><LoaderCircle className="spin"/>Loading scan...</div>}
 {report&&<><div className="report-heading"><div><div className="eyebrow">{report.mode==='ai'?'AI AUDIT REPORT':'AUDIT REPORT'}</div><h2><GitFork size={22}/>{report.repository}</h2><p><code>{report.commit.slice(0,7)}</code>  /  {labels[scan!.status]}  /  Engine {report.engine_version}{report.mode&&(' / '+(report.mode==='ai'?'AI-assisted':'AI-free'))}</p>{report.profile&&<p className="profile-note">{report.profile.ecosystems.join(" + ")} / {report.profile.kind} profile</p>}{report.engine_version!=="0.2.0"&&<p className="legacy-note">Saved under an earlier methodology. Run a new audit for all-language checks.</p>}</div><div className="exports"><WaterRippleButton shape="rounded" className="water-small" onClick={()=>download('json')}><ArrowDownToLine size={16}/>JSON</WaterRippleButton><WaterRippleButton shape="rounded" className="water-small" onClick={()=>download('markdown')}><ArrowDownToLine size={16}/>Markdown</WaterRippleButton><button disabled={deleting!==null} onClick={()=>remove(scan!)}><Trash2 size={16}/>Delete report</button></div></div>
 {report.mode!=='rules'&&<section className="panel ai-panel" aria-labelledby="ai-heading">
  <div><h2 id="ai-heading">AI review</h2>
  <p>{report.ai_review
   ? (report.ai_review.findings.length ? "AI notes appear inside the expanded checks below." : "There are no failed or unknown checks to review.")
   : aiAvailable ? "Get a short explanation and a specific next step for failed or unknown checks. This sends saved findings and short evidence excerpts to the configured AI provider."
   : "AI review needs a server-side API key. You can still read the audit explanations below."}</p>
  {reviewPending&&<p role="status">Preparing your review and installation guide…</p>}
  {!report.ai_review&&!reviewPending&&reviewError&&<p role="alert" className="ai-error">{reviewError}</p>}</div>
  {report.ai_review&&<WaterRippleButton className="water-action" aria-haspopup="dialog" onClick={()=>setReaderId(scan!.id)}><NotebookTabs size={16}/>View AI report</WaterRippleButton>}
  {!report.ai_review&&<WaterRippleButton className="water-action" disabled={!aiAvailable||aiPendingId!==null}
   onClick={()=>scan&&generateReview(scan.id)}>{reviewPending?'Generating review...':'Generate AI review'}</WaterRippleButton>}
 </section>}
 {priorities.length>0&&<section className="review-priorities">
  <h2>What to fix first</h2>
  <ol>{priorities.map(({note,check})=><li key={note.rule_id}>
   <strong>{beginner[note.rule_id]?.[0]??check?.title}</strong>
   <p>{note.suggestion}</p>
  </li>)}</ol>
 </section>}
 {report.ai_review?.installation_guide&&<InstallationGuide guide={report.ai_review.installation_guide} commit={report.commit}/>}
 {report.ai_review&&!report.ai_review.installation_guide&&<p className="legacy-note">For an installation guide, start a new AI-assisted scan of this repository.</p>}
 <FindingsChart results={report.results}/>
 <section className="summary-grid"><div className="panel readiness"><div className="score-ring" style={{'--score':`${report.score??0}%`} as React.CSSProperties}><div><strong>{report.score??'N/A'}</strong><span>OUT OF 100</span></div></div><div><h3>Readiness score</h3><span className={'pill '+(report.provisional?'warn':'neutral')}>{report.provisional?'Provisional':'Evidence-based'}</span><p>Confirmed credit from<br/>applicable checks.</p><small>Possible range: {report.score??'N/A'} to {report.possible_max??'N/A'}</small></div></div><div className="panel stat"><span><ShieldEllipsis size={19}/>Inspection coverage</span><strong>{report.coverage??'N/A'}<small>%</small></strong><div className="bar"><i style={{width:`${report.coverage??0}%`}}/></div><p>{report.manifest.files_inspected} files inspected  /  {report.manifest.paths_discovered} paths</p></div><div className="panel stat"><span><AlertTriangle size={19}/>Checks to address</span><strong>{issues}<small> issues</small></strong><p>{unknown} unknown checks<br/>{report.results.filter(r=>r.status==='PASS').length} checks passed</p></div></section>
 <section className="panel categories"><div className="panel-heading"><h2>Checks by category</h2><span>Category readiness</span></div><div className="category-grid">{Object.entries(report.categories).map(([name,s])=><button className={'category '+(category===name?'chosen':'')} key={name} onClick={()=>setCategory(category===name?'All categories':name)}><div><PanelsTopLeft size={17}/><span>{name}</span><b>{s.score??'N/A'}<small>/100</small></b></div><div className="bar"><i style={{width:`${s.score??0}%`}}/></div><small>{s.coverage??'N/A'}% coverage</small></button>)}</div></section>
 <section className="panel findings"><div className="panel-heading"><div><h2>Findings & evidence</h2><p>Expand a check to see what the scan found and what to do next.</p></div><label className="select-label"><span className="sr-only">Filter category</span><select value={category} onChange={e=>setCategory(e.target.value)}><option>All categories</option>{Object.keys(report.categories).map(c=><option key={c}>{c}</option>)}</select><ChevronDown size={15}/></label></div><div className="tabs" role="group" aria-label="Filter check status">{['All checks','Issues','Passed','Unknown','Not applicable'].map(f=><button key={f} className={filter===f?'active':''} onClick={()=>setFilter(f)}>{f}</button>)}</div><div>{findings?.map(r=>{const note=report.ai_review?.findings.find(n=>n.rule_id===r.rule_id);return <details key={r.rule_id} className="finding"><summary><span className={'status-icon '+r.status.toLowerCase()}>{r.status==='PASS'?<Check size={17}/>:r.status==='FAIL'?<AlertTriangle size={17}/>:<HelpCircle size={17}/>}</span><div className="finding-title"><strong>{beginner[r.rule_id]?.[0]??r.title}</strong><small>{r.rule_id}  /  {r.category}  /  {r.weight} points</small></div><span className={'pill '+(r.status==='FAIL'?'warn':r.status==='PASS'?'good':'neutral')}>{r.status==='FAIL'?'Needs work':r.status==='UNKNOWN'?'Could not verify':r.status==='PASS'?'Passed':'Not applicable'}</span><ChevronDown className="disclosure" size={17}/></summary><div className="finding-body"><div className="explanation"><strong>{r.status==='FAIL'?'Why this needs work':'What the scan found'}</strong>
 <p>{note?.explanation??(r.status==='FAIL'?(beginner[r.rule_id]?.[1]??r.confidence_reason):r.confidence_reason)}</p>
 </div><div className="recommendation"><strong>What to do next</strong><p>{note?.suggestion??r.recommendation}</p></div>
 {note&&<p className="fine-print">AI review. <span>{r.confidence_reason}</span></p>}{r.evidence.map((e,i)=><div className="evidence" key={i}><a href={e.url} target="_blank" rel="noreferrer">{e.path}{e.line?':'+e.line:''}<ExternalLink size={13}/></a>{e.excerpt&&<pre>{e.excerpt}</pre>}</div>)}{!r.evidence.length&&<p className="fine-print">Searched scope: {r.searched_scope}</p>}<p className="fine-print">Detection confidence: {r.confidence}. This is not a probability of successful reproduction.</p></div></details>})}{!findings?.length&&<p className="empty-copy">No checks match these filters.</p>}</div></section>
 <section className="limitations"><ShieldEllipsis size={20}/><div><strong>Readiness is a starting point, not a reproduction guarantee.</strong>{report.limitations.map(l=><p key={l}>{l}</p>)}{!!Object.keys(report.manifest.skipped).length&&<details><summary>{Object.keys(report.manifest.skipped).length} files could not be inspected</summary>{Object.entries(report.manifest.skipped).map(([p,r])=><p key={p}><code>{p}</code> N/A {r}</p>)}</details>}</div></section></>}
 </>}<footer><span>RepoLens</span><span>Static analysis. Transparent rules.</span></footer></main></div>
 {report?.ai_review&&scan&&readerId===scan.id&&<AiReportDialog report={report} review={report.ai_review} scanId={scan.id} names={beginner} onClose={()=>setReaderId(null)}/>}
 {method&&<Methodology onClose={()=>setMethod(false)}/>}
 </div>
}
