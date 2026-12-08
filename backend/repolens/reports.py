import html
import re

def safe(value):
    # Avoid turning untrusted repository content into active HTML or Markdown.
    return re.sub(r'([\\`*_{}\[\]()#+!|>~-])',r'\\\1',html.escape(str(value))).replace('\n',' ')

def markdown(report):
    lines = [f"# RepoLens audit: {safe(report['repository'])}", '',f"Commit: {safe(report['commit'])}",
             f"Method: {report['engine_version']} / {report['policy_version']}",
             f"Readiness: {report['score']} / 100 | Coverage: {report['coverage']}% | Possible maximum: {report['possible_max']}",
             f"Provisional: {report['provisional']}", '', '## Findings']
    if report.get('profile'):
        lines[2:2] = ['Profile: '+safe(report['profile']['kind'])+' / '+safe(', '.join(report['profile']['ecosystems'])), '']
    notes = {note['rule_id']: note for note in report.get('ai_review', {}).get('findings', [])}
    for r in report['results']:
        lines += ['',f"### {r['rule_id']} — {safe(r['title'])}",f"Status: {r['status']} | Severity: {r['severity']} | Weight: {r['weight']}",
                  safe(r['confidence_reason']),safe(r['recommendation'])]
        if note := notes.get(r['rule_id']):
            lines.extend(['', 'AI explanation: ' + safe(note['explanation']),
                          'Suggested next step: ' + safe(note['suggestion'])])
        for e in r['evidence']:
            lines.append(f"- {safe(e['path'])}, line {e['line'] or 'not applicable'}: {safe(e['excerpt'])}")
            lines.append(f"  Source: {e['url']}")
        if not r['evidence']: lines.append('Searched scope: '+safe(r['searched_scope']))
    guide = report.get('ai_review', {}).get('installation_guide')
    if guide:
        lines += ['', '## AI installation guide']
        for index, step in enumerate(guide['steps'], 1):
            stage = step.get('stage')
            prefix = safe(stage.capitalize()) + ' — ' if stage else ''
            lines.append(f"{index}. {prefix}{safe(step['title'])}")
            lines.append(f"   {safe(step['instruction'])}")
            if step.get('directory'):
                lines.append('   Working directory: ' + safe(step['directory']))
            if step.get('origin') == 'inferred':
                lines.append('   This command is inferred from the linked project file.')
            elif step.get('origin') == 'detected':
                lines.append('   Requirement detected in the linked project file.')
            if step.get('command'):
                lines.append('   Command: ' + safe(step['command']))
            lines.append('   Source: ' + step['url'])
        lines.extend('- To confirm: ' + safe(gap) for gap in guide['gaps'])
    lines += ['', '## Limitations'] + ['- '+safe(x) for x in report['limitations']]
    lines += ['', '## Acquisition', f"Files inspected: {report['manifest']['files_inspected']}",f"Complete tree: {report['manifest']['tree_complete']}"]
    lines += ['- '+safe(p)+': '+safe(reason) for p,reason in report['manifest']['skipped'].items()]
    return '\n'.join(lines)+'\n'
