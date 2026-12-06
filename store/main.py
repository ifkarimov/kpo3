'''Хранение исходников и учёт сдач'''
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from os import getenv
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import FastAPI, File, Form, HTTPException, Response, UploadFile

from common.database import connect
from common.models import AssignmentId, MAX_FILE_SIZE, StudentName, Submission


DATABASE = Path(getenv('STORE_DB', 'data/store.db'))
FIELDS = 'submission_id, student, assignment_id, filename, submitted_at'


@asynccontextmanager
async def lifespan(app: FastAPI):
    with connect(DATABASE) as db:
        db.execute('CREATE TABLE IF NOT EXISTS artifacts (submission_id TEXT PRIMARY KEY, student TEXT NOT NULL, assignment_id TEXT NOT NULL, filename TEXT NOT NULL, submitted_at TEXT NOT NULL, content BLOB NOT NULL)')
        db.execute('CREATE INDEX IF NOT EXISTS artifacts_by_assignment ON artifacts(assignment_id, submitted_at)')
    yield


app = FastAPI(title = 'ВышBuild - Store', lifespan = lifespan)


@app.put('/artifacts/{submission_id}', status_code = 201)
def save_artifact(submission_id: UUID, student: Annotated[StudentName, Form()], assignment_id: Annotated[AssignmentId, Form()], file: Annotated[UploadFile, File()]) -> Submission:
    content = file.file.read(MAX_FILE_SIZE + 1)
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(413, 'Размер файла превышает 8 МиБ')
    filename = (file.filename or '').replace('\\', '/').rsplit('/', 1)[-1]
    if not filename.strip():
        raise HTTPException(422, 'У файла должно быть имя')
    submitted_at = datetime.now(timezone.utc).isoformat()
    with connect(DATABASE) as db:
        cursor = db.execute('INSERT OR IGNORE INTO artifacts VALUES (?, ?, ?, ?, ?, ?)', (str(submission_id), student, assignment_id, filename, submitted_at, content))
        if cursor.rowcount == 0:
            raise HTTPException(409, 'Этот номер сдачи уже занят')
    return Submission(submission_id = submission_id, student = student, assignment_id = assignment_id, filename = filename, submitted_at = submitted_at)


@app.get('/artifacts/{submission_id}')
def get_artifact(submission_id: UUID) -> Submission:
    with connect(DATABASE) as db:
        row = db.execute(f'SELECT {FIELDS} FROM artifacts WHERE submission_id = ?', (str(submission_id),)).fetchone()
    if row is None:
        raise HTTPException(404, 'Сдача не найдена')
    return Submission(**row)


@app.get('/artifacts/{submission_id}/content', response_class = Response)
def get_content(submission_id: UUID) -> Response:
    with connect(DATABASE) as db:
        row = db.execute('SELECT content FROM artifacts WHERE submission_id = ?', (str(submission_id),)).fetchone()
    if row is None:
        raise HTTPException(404, 'Файл не найден')
    return Response(row['content'], media_type = 'application/octet-stream')


@app.get('/assignments/{assignment_id}/artifacts')
def list_artifacts(assignment_id: AssignmentId) -> list[Submission]:
    with connect(DATABASE) as db:
        rows = db.execute(f'SELECT {FIELDS} FROM artifacts WHERE assignment_id = ? ORDER BY submitted_at, submission_id', (assignment_id,)).fetchall()
    return [Submission(**row) for row in rows]
