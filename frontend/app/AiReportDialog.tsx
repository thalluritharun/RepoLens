"use client";
import {useEffect, useRef, useState} from 'react';
import {ChevronDown, Download, FileJson, Maximize, Minimize, X} from 'lucide-react';
import {WaterRippleButton} from '../components/ui/waterripplebutton';
import {InstallationGuide} from './ReportDashboard';
import type {AiReview, AuditReport} from './audit-types';

const outcomes:Record<string,string>={PASS:'Passed',FAIL:'Needs work',UNKNOWN:'Could not verify',NOT_APPLICABLE:'Not applicable'};
const purpose:Record<string,string>={
 DOC01:'A README gives someone opening the repository a place to start.',
 DOC02:'A description helps readers decide whether this project solves their problem.',
 DOC03:'Setup instructions tell a new contributor what to install and in what order.',
 ENV01:'A dependency or build manifest tells tooling which components the project needs.',
 ENV02:'Version constraints reduce the chance that a newer dependency changes the result.',
 ENV03:'A lockfile or exact versions help two installations resolve the same dependencies.',
 RUN01:'A documented command gives a new user a concrete starting point for running the project.',
 RUN02:'A launch example is more useful when its referenced script or task exists at the audited commit.',
 RUN03:'An example output helps someone recognize a successful run.',
 DATA01:'Identifying the dataset helps others locate the inputs used by the project.',
 DATA02:'Acquisition instructions explain how to obtain the right inputs before running the project.',
 DATA03:'Preparation steps explain how raw data becomes the input expected by the project.',
 TEST01:'Test files provide repeatable checks that other contributors can inspect.',
 TEST02:'A documented test command helps someone run the same verification locally.',
 TEST03:'An expected value or acceptance criterion helps users interpret their own results.',
 TRACE01:'A license explains the terms under which others can use and share the project.',
 TRACE02:'Attribution information tells readers who created the work and how to credit them.',
 TRACE03:'A version history helps readers connect a change in behavior to a particular release.'
};

const statusOptions = [
  ['ALL', 'All checks'],
  ['FAIL', outcomes.FAIL],
  ['UNKNOWN', outcomes.UNKNOWN],
  ['PASS', outcomes.PASS],
  ['NOT_APPLICABLE', outcomes.NOT_APPLICABLE],
] as const;

type StatusFilter = typeof statusOptions[number][0];
type ReportDialogProps = {
  report: AuditReport;
  review: AiReview;
  scanId: string;
  names: Record<string, [string, string]>;
  onClose: () => void;
};

export default function AiReportDialog({report, review, scanId, names, onClose}: ReportDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [fullScreen, setFullScreen] = useState(false);
  const [filter, setFilter] = useState<StatusFilter>('ALL');

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    const previousFocus = document.activeElement as HTMLElement | null;
    const overflow = document.body.style.overflow;
    dialog.showModal();
    document.body.style.overflow = 'hidden';
    return () => {
      dialog.close();
      document.body.style.overflow = overflow;
      previousFocus?.focus();
    };
  }, []);

  const notes = new Map(review.findings.map(note => [note.rule_id, note]));
  const titleFor = (check: AuditReport['results'][number]) => names[check.rule_id]?.[0] ?? check.title;
  const fixes = report.results.filter(check => check.status === 'FAIL');
  const priorities = [...fixes].sort((a, b) => b.weight - a.weight).slice(0, 3);
  const categories = Array.from(new Set(report.results.map(check => check.category)));
  const matchesFilter = (status: string) => filter === 'ALL' || status === filter;
  const visibleCount = report.results.filter(check => matchesFilter(check.status)).length;
  const fullScreenLabel = fullScreen ? 'Exit full screen' : 'Full screen';
  const FullScreenIcon = fullScreen ? Minimize : Maximize;

  function jumpTo(id: string) {
    const section = document.getElementById(id);
    section?.scrollIntoView({block: 'start'});
    section?.querySelector<HTMLElement>('h2, h3')?.focus({preventScroll: true});
  }

  return (
    <dialog ref={dialogRef} className={'ai-reader' + (fullScreen ? ' reader-full-screen' : '')}
      aria-labelledby="reader-title"
      onCancel={event => {
        event.preventDefault();
        if (fullScreen) setFullScreen(false);
        else onClose();
      }}
      onClick={event => { if (event.target === event.currentTarget) onClose(); }}>
      <div className="reader-frame">
        <header className="reader-head">
          <div className="reader-identity">
            <p>AI review</p>
            <h2 id="reader-title">{report.repository}</h2>
            <small>Commit {report.commit.slice(0, 7)}{review.model && ' · ' + review.model}</small>
          </div>
          <div className="reader-actions">
            <WaterRippleButton shape="rounded" className="reader-full-toggle water-small" onClick={() => setFullScreen(!fullScreen)}
              aria-label={fullScreenLabel} title={fullScreenLabel}>
              <FullScreenIcon size={16} aria-hidden="true"/>
              <span>{fullScreenLabel}</span>
            </WaterRippleButton>
            <WaterRippleButton shape="circle" className="water-icon" autoFocus onClick={onClose} aria-label="Close AI report">
              <X size={20} aria-hidden="true"/>
            </WaterRippleButton>
          </div>
        </header>
        <div className="reader-scroll">
          <section className="reader-downloads" aria-label="Download options">
            <strong>Download report</strong>
            <a download href={'/api/scans/' + scanId + '/export?format=markdown'}><Download size={16}/>Markdown</a>
            <a download href={'/api/scans/' + scanId + '/export?format=json'}><FileJson size={16}/>JSON</a>
          </section>
          <div className="reader-body">
            <nav className="reader-nav" aria-label="Report contents">
              <button type="button" onClick={() => jumpTo('reader-overview')}>Overview</button>
              <button type="button" onClick={() => jumpTo('reader-criteria')}>Audit checks</button>
              {review.installation_guide && <button type="button" onClick={() => jumpTo('reader-guide')}>Installation guide</button>}
            </nav>
            <div className="reader-sections">
              <section id="reader-overview" className="reader-overview">
                <h3 tabIndex={-1}>At a glance</h3>
                <dl className="reader-metrics">
                  <div><dt>Readiness score</dt><dd>{report.score ?? 'N/A'}{report.score !== null && <small> / 100</small>}</dd></div>
                  <div><dt>Inspection coverage</dt><dd>{report.coverage ?? 'N/A'}{report.coverage !== null && '%'}</dd></div>
                  <div><dt>Checks to address</dt><dd>{fixes.length}<small> / {report.results.length}</small></dd></div>
                </dl>
                {report.provisional && <p className="reader-provisional">This score is provisional. Check the unverified findings before drawing conclusions.</p>}
                {priorities.length > 0 && (
                  <div className="reader-priorities">
                    <h4>What to fix first</h4>
                    <ol>
                      {priorities.map(check => (
                        <li key={check.rule_id}>
                          <strong>{titleFor(check)}</strong>
                          <p>{notes.get(check.rule_id)?.suggestion ?? check.recommendation}</p>
                        </li>
                      ))}
                    </ol>
                  </div>
                )}
              </section>
              <section id="reader-criteria" className="reader-criteria">
                <h3 tabIndex={-1}>Audit checks</h3>
                <div className="reader-filters" role="group" aria-label="Filter audit checks">
                  {statusOptions.map(([status, label]) => {
                    const count = status === 'ALL' ? report.results.length : report.results.filter(check => check.status === status).length;
                    return <button key={status} type="button" aria-pressed={filter === status}
                      onClick={() => setFilter(status)}>{label} <span>{count}</span></button>;
                  })}
                </div>
                <p className="sr-only" role="status">{visibleCount} of {report.results.length} audit checks shown</p>
                {visibleCount === 0 && <p className="reader-empty">No checks have this outcome.</p>}
                {categories.map(category => {
                  const checks = report.results.filter(check => check.category === category);
                  return (
                    <section className="reader-category" key={category} hidden={!checks.some(check => matchesFilter(check.status))}>
                      <h4>{category}</h4>
                      {checks.map(check => {
                        const note = notes.get(check.rule_id);
                        return (
                          <details className="reader-check" key={check.rule_id} hidden={!matchesFilter(check.status)}>
                            <summary>
                              <span className="reader-check-title">{titleFor(check)}</span>
                              <span className={'reader-status ' + check.status.toLowerCase()}>{outcomes[check.status] ?? check.status}</span>
                              <ChevronDown size={16} aria-hidden="true"/>
                            </summary>
                            <div className="reader-check-body">
                              <small>{check.rule_id} · {check.weight} points</small>
                              {purpose[check.rule_id] && <p>{purpose[check.rule_id]}</p>}
                              <strong>{note ? 'AI explanation' : 'What the scan found'}</strong>
                              <p>{note?.explanation ?? check.confidence_reason}</p>
                              <strong>{note ? 'Suggested next step' : 'Audit guidance'}</strong>
                              <p>{note?.suggestion ?? check.recommendation}</p>
                              <strong>Evidence</strong>
                              {note && <p>{check.confidence_reason}</p>}
                              {check.evidence.length ? check.evidence.map((evidence, index) => (
                                <div className="reader-source" key={index}>
                                  <a href={evidence.url} target="_blank" rel="noreferrer">
                                    {evidence.path}{evidence.line ? '#L' + evidence.line : ''}
                                  </a>
                                  {evidence.excerpt && <pre>{evidence.excerpt}</pre>}
                                </div>
                              )) : <p>{check.searched_scope}</p>}
                            </div>
                          </details>
                        );
                      })}
                    </section>
                  );
                })}
              </section>
              {review.installation_guide && (
                <InstallationGuide id="reader-guide" guide={review.installation_guide} commit={report.commit}/>
              )}
            </div>
          </div>
        </div>
      </div>
    </dialog>
  );
}
