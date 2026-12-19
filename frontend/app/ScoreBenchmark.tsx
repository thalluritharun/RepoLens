import {Check, ChevronDown, Gauge} from 'lucide-react';
import type {AuditReport} from './audit-types';
import styles from './score-benchmark.module.css';

const bands = [
  {min: 0, label: 'Getting started', color: 'clay', detail: 'The scan could confirm very few of the steps someone would need to reproduce this project.'},
  {min: 20, label: 'Early progress', color: 'copper', detail: 'Some pieces are in place. A new contributor would still need help filling in gaps in the setup or verification process.'},
  {min: 40, label: 'Taking shape', color: 'gold', detail: 'Several pieces are documented. The remaining checks show where a new contributor may need to guess.'},
  {min: 70, label: 'Great work', color: 'sage', detail: 'The project meets most of the weighted checks. Focus on the remaining gaps to make it easier for someone else to repeat your work.'},
  {min: 80, label: 'Excellent', color: 'pine', detail: 'The scan found strong evidence that someone else can set up and verify this project. Keep those instructions current as the project changes.'},
] as const;

export function ScoreGuide({active}: {active?: number}) {
  return <details className={styles.guide}>
    <summary><span>How to read the score</span><ChevronDown size={15} aria-hidden="true"/></summary>
    <p>RepoLens measures reproducibility using weighted checks for documentation, setup, and verification. These ranges are RepoLens guidelines.</p>
    <ul>
      {bands.map((band, i) => <li key={band.min} aria-current={active === band.min ? 'true' : undefined}>
        <span className={styles.range}>{band.min}{i === bands.length - 1 ? '–100' : ' to under ' + bands[i + 1].min}</span>
        <span>{band.label}</span>
        {active === band.min && <span className={styles.current}><Check size={13} aria-hidden="true"/>Your band</span>}
      </li>)}
    </ul>
  </details>;
}

type Score = Pick<AuditReport, 'score' | 'coverage' | 'possible_max' | 'provisional'>;

export default function ScoreBenchmark({score, coverage, possible_max, provisional}: Score) {
  const band = score != null && coverage !== 0 ? bands.filter(item => score >= item.min).pop() : undefined;
  const next = band && bands.find(item => item.min > band.min);
  const gap = next && score != null ? Number((next.min - score).toFixed(1)) : null;
  const hasRange = score != null && possible_max != null && possible_max > score;
  const title = band?.label ?? (score == null ? 'Unscored' : 'Awaiting evidence');
  const detail = band?.detail ?? (score == null
    ? 'No checks applied to this scan, so there is no readiness score to interpret.'
    : 'Every applicable check is still unverified. There is too little evidence to assign a readiness band.');

  return <section className={styles.card} aria-label="Reproducibility readiness">
    <header className={styles.header}>
      <span><Gauge size={17} aria-hidden="true"/>Reproducibility readiness</span>
      {provisional && score != null && <span className={styles.flag}>Provisional</span>}
    </header>
    <div className={styles.verdict}>
      <div className={styles.number}>{score ?? 'N/A'}{score != null && <small> / 100</small>}</div>
      <div>
        <div className={styles.rating}><h3>{title}</h3>
          {band && <span>{band.min === 0 ? 'Under 20' : band.min + '+'} points</span>}
        </div>
        <p>{detail}</p>
      </div>
    </div>
    {band && score != null && <>
      <div className={styles.ruler} aria-hidden="true">
        <div className={styles.track}>{bands.map((item, i) => <i key={item.min}
          className={styles[item.color]} style={{width: ((bands[i + 1]?.min ?? 100) - item.min) + '%'}}/>)}</div>
        <span className={styles.marker} style={{left: score + '%'}}/>
        {[...bands.map(item => item.min), 100].map(tick => <small key={tick} style={{left: tick + '%'}}>{tick}</small>)}
      </div>
      {next && gap != null && <p className={styles.milestone}><strong>{gap} {gap === 1 ? 'point' : 'points'}</strong> to {next.label}</p>}
    </>}
    {hasRange && <p className={styles.uncertainty}>Unverified checks leave a possible range of <strong>{score}–{possible_max}</strong>.</p>}
    <ScoreGuide active={band?.min}/>
  </section>;
}
