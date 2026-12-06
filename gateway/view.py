from html import escape
from pathlib import Path
from string import Template

from common.models import AssignmentSummary


PAGE = Template(Path(__file__).with_name('summary.html').read_text(encoding = 'utf-8'))
LABELS = {'passed': 'Пройдена', 'failed': 'Не пройдена', 'pending': 'Ожидает проверки'}


def render_summary(summary: AssignmentSummary) -> str:
    rows = []
    for item in summary.reports:
        link = f'/submissions/{item.submission_id}/file'
        submitted_at = item.submitted_at.strftime('%d.%m.%Y %H:%M')
        rows.append(f'''<tr>
<td>{escape(item.student)}</td>
<td><a href='{link}'>{escape(item.filename)}</a></td>
<td>{submitted_at}</td>
<td><span class='{item.status}'>{LABELS[item.status]}</span></td>
<td>{escape(item.details)}</td>
</tr>''')
    if not rows:
        rows.append('<tr><td colspan=5>По этому заданию пока нет сдач.</td></tr>')
    return PAGE.substitute(assignment = escape(summary.assignment_id), total = summary.total, passed = summary.passed, failed = summary.failed, pending = summary.pending, rows = ''.join(rows))
