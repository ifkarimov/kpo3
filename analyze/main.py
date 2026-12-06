'''Проверка сохранённых файлов и хранение отчётов'''
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from os import getenv
from pathlib import Path
from uuid import UUID

from fastapi import FastAPI, HTTPException

from analyze.checks import check_file
from common.client import request_service
from common.database import connect
from common.models import AssignmentId, Report, Submission


DATABASE = Path(getenv('ANALYZE_DB', 'data/analyze.db'))


@asynccontextmanager
async def lifespan(app: FastAPI):
    with connect(DATABASE) as db:
        db.execute('CREATE TABLE IF NOT EXISTS reports (submission_id TEXT PRIMARY KEY, assignment_id TEXT NOT NULL, status TEXT NOT NULL, successful INTEGER NOT NULL, details TEXT NOT NULL, checked_at TEXT NOT NULL)')
        db.execute('CREATE INDEX IF NOT EXISTS reports_by_assignment ON reports(assignment_id)')
    yield


app = FastAPI(title = 'ВышBuild - Analyze', lifespan = lifespan)


def find_report(submission_id: UUID) -> Report | None:
    with connect(DATABASE) as db:
        row = db.execute('SELECT * FROM reports WHERE submission_id = ?', (str(submission_id),)).fetchone()
    return Report(**row) if row else None


@app.get('/reports/{submission_id}')
def get_report(submission_id: UUID) -> Report:
    report = find_report(submission_id)
    if report is None:
        raise HTTPException(404, 'Отчёт пока не создан')
    return report


@app.post('/reports')
def analyze(submission: Submission) -> Report:
    report = find_report(submission.submission_id)
    if report is not None:
        return report
    response = request_service('Store', 'GET', f'/artifacts/{submission.submission_id}/content')
    successful, details = check_file(submission.filename, response.content)
    status = 'passed' if successful else 'failed'
    checked_at = datetime.now(timezone.utc).isoformat()
    with connect(DATABASE) as db:
        db.execute('INSERT OR IGNORE INTO reports VALUES (?, ?, ?, ?, ?, ?)', (str(submission.submission_id), submission.assignment_id, status, successful, details, checked_at))
    return get_report(submission.submission_id)


@app.get('/assignments/{assignment_id}/reports')
def list_reports(assignment_id: AssignmentId) -> list[Report]:
    with connect(DATABASE) as db:
        rows = db.execute('SELECT * FROM reports WHERE assignment_id = ?', (assignment_id,)).fetchall()
    return [Report(**row) for row in rows]
