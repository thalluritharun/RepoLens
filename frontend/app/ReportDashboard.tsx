"use client";

import {useState} from 'react';
import {ListChecks, CheckCheck, ClipboardCopy, ExternalLink, ListFilter} from 'lucide-react';
import {CollectionDonutChart} from '../components/watermelon/collection-donut-chart';

type GuideStep = {
  title:string; instruction:string; source:string; line:number|null; url:string; command?:string|null;
  directory?:string|null; origin?:'documented'|'detected'|'inferred';
  stage?:'prerequisites'|'dependencies'|'configuration'|'launch'|'verification'|'';
};
export type Guide = {steps:GuideStep[]; gaps:string[]};

const guideStages = {
  prerequisites:'Prerequisites', dependencies:'Install dependencies', configuration:'Configure',
  launch:'Launch', verification:'Verify',
} as const;
const stepOrigins = {documented:'Documented', detected:'Detected in project files', inferred:'Inferred command'};

function CopyCommand({command}:{command:string}) {
  const [state,setState]=useState<'idle'|'copied'|'failed'>('idle');
  async function copy() {
    try { await navigator.clipboard.writeText(command); setState('copied'); }
    catch { setState('failed'); }
  }
  return <div className="guide-command"><code>{command}</code>
    <button aria-label="Copy setup command" onClick={copy}>{state==='copied'?<CheckCheck size={16}/>:<ClipboardCopy size={16}/>}</button>
    <small role="status">{state==='copied'?'Copied':state==='failed'?'Select the command to copy it.':''}</small></div>;
}

export function InstallationGuide({guide,commit,id="installation-guide"}:{guide:Guide;commit:string;id?:string}) {
  const hasInferredSteps = guide.steps.some(step=>step.origin==='inferred');
  return <section className="installation-guide" id={id}>
    <div className="report-section-title"><ListChecks aria-hidden="true"/><h2 id={id + "-heading"} tabIndex={-1}>Installation guide</h2></div>
    <p className="guide-intro">Setup for commit <code>{commit.slice(0,7)}</code>. {hasInferredSteps
      ? 'Inferred commands are suggested from the project’s tooling and configuration. Review them before running.'
      : 'Open the source links for the file behind each step.'}</p>
    <ol>{guide.steps.map((step,i)=><li key={i}><span className="step-index">{i+1}</span><div>
      <div className="guide-step-meta">
        {step.stage && <span>{guideStages[step.stage]}</span>}
        <span>{stepOrigins[step.origin??'documented']}</span>
      </div>
      <h3>{step.title}</h3><p>{step.instruction}</p>
      {step.directory && <p className="guide-directory">Working directory <code>{step.directory==='.'?'Repository root':step.directory}</code></p>}
      {step.command&&<CopyCommand command={step.command}/>}
      <a href={step.url} target="_blank" rel="noreferrer">{step.source}{step.line?' : '+step.line:''}<ExternalLink size={12}/></a>
    </div></li>)}</ol>
    {!!guide.gaps.length&&<div className="guide-gaps"><strong>Details to confirm</strong><ul>{guide.gaps.map((gap,i)=><li key={i}>{gap}</li>)}</ul></div>}
  </section>;
}

const states=[
  ['PASS','Passed','var(--chart-pass)'],['FAIL','Needs work','var(--chart-fail)'],['UNKNOWN','Unverified','var(--chart-unknown)'],['NOT_APPLICABLE','Inapplicable','var(--chart-na)']
] as const;

export function FindingsChart({results}:{results:{status:string}[]}) {
  const data=states.map(([status,name,fill])=>({name,fill,value:results.filter(row=>row.status===status).length})).filter(x=>x.value);
  return <section className="chart-surface"><h2>Check breakdown</h2><div className="chart-layout">
    <CollectionDonutChart data={data} total={results.length} label="checks" size={158}/>
    <ul>{data.map(x=><li key={x.name}><i style={{background:x.fill}}/>{x.name}<b>{x.value}</b></li>)}</ul>
  </div></section>;
}

export function LibrarySearch({query,onChange}:{query:string;onChange:(value:string)=>void}) {
  return <label className="library-search"><ListFilter size={17}/><input type="search" aria-label="Search report library"
    placeholder="Find a repository in your reports" value={query} onChange={event=>onChange(event.target.value)}/></label>;
}
