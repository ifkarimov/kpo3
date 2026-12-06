'''Приём сдач и сводка по заданию'''
from typing import Annotated
from urllib.parse import quote
from uuid import UUID, uuid4

from fastapi import FastAPI, File, Form, HTTPException, Response, UploadFile
from fastapi.responses import HTMLResponse

from common.client import request_service
from common.models import AssignmentId, AssignmentSummary, MAX_FILE_SIZE, StudentName, Submission, SubmissionResult
from gateway.view import render_summary


app = FastAPI(title = 'ВышBuild', description = 'Сдайте файл, получите результат проверки и посмотрите сводку по заданию.', responses = {503: {'description': 'Store или Analyze недоступен'}})


def make_result(submission: dict, report: dict | None) -> SubmissionResult:
    if report is None:
        report = dict(status = 'pending', successful = None, details = 'Отчёт пока не создан', checked_at = None)
    return SubmissionResult(**(submission | report))


def run_analysis(submission: dict) -> SubmissionResult:
    try:
        report = request_service('Analyze', 'POST', '/reports', json = submission).json()
    except HTTPException as error:
        detail = dict(message = 'Сдача сохранена. Проверку можно повторить по её номеру.', submission_id = submission['submission_id'], reason = error.detail)
        raise HTTPException(error.status_code, detail) from error
    return make_result(submission, report)


def load_submission(submission_id: UUID) -> dict:
    return request_service('Store', 'GET', f'/artifacts/{submission_id}').json()


@app.post('/submissions', status_code = 201, summary = 'Сдать работу', responses = {413: {'description': 'Файл больше 8 МиБ'}})
def submit(student: Annotated[StudentName, Form()], assignment_id: Annotated[AssignmentId, Form()], file: Annotated[UploadFile, File()]) -> SubmissionResult:
    content = file.file.read(MAX_FILE_SIZE + 1)
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(413, 'Размер файла превышает 8 МиБ')
    submission_id = uuid4()
    try:
        response = request_service('Store', 'PUT', f'/artifacts/{submission_id}', data = dict(student = student, assignment_id = assignment_id), files = {'file': (file.filename, content)})
    except HTTPException as error:
        if error.status_code == 503:
            detail = dict(message = 'Не удалось подтвердить сохранение файла. Проверьте сдачу по её номеру.', submission_id = str(submission_id), reason = error.detail)
            raise HTTPException(503, detail) from error
        raise
    return run_analysis(response.json())


@app.post('/submissions/{submission_id}/check', summary = 'Получить или завершить проверку сохранённой сдачи')
def retry_check(submission_id: UUID) -> SubmissionResult:
    return run_analysis(load_submission(submission_id))


@app.get('/submissions/{submission_id}/report', summary = 'Получить результат одной сдачи')
def submission_report(submission_id: UUID) -> SubmissionResult:
    submission = load_submission(submission_id)
    try:
        report = request_service('Analyze', 'GET', f'/reports/{submission_id}').json()
    except HTTPException as error:
        if error.status_code != 404:
            raise
        report = None
    return make_result(submission, report)


@app.get('/submissions/{submission_id}/file', response_class = Response, summary = 'Скачать исходный файл', responses = {200: {'content': {'application/octet-stream': {}}}, 404: {'description': 'Сдача не найдена'}})
def download(submission_id: UUID) -> Response:
    submission = Submission(**load_submission(submission_id))
    response = request_service('Store', 'GET', f'/artifacts/{submission_id}/content')
    filename = quote(submission.filename, safe = '')
    disposition = f'attachment; filename*=UTF-8\'\'{filename}'
    return Response(response.content, media_type = 'application/octet-stream', headers = {'Content-Disposition': disposition})


@app.get('/assignments/{assignment_id}/reports', summary = 'Получить сводку по заданию')
def assignment_reports(assignment_id: AssignmentId) -> AssignmentSummary:
    submissions = request_service('Store', 'GET', f'/assignments/{assignment_id}/artifacts').json()
    reports = request_service('Analyze', 'GET', f'/assignments/{assignment_id}/reports').json()
    by_id = {report['submission_id']: report for report in reports}
    results = [make_result(item, by_id.get(item['submission_id'])) for item in submissions]
    passed = sum(item.status == 'passed' for item in results)
    failed = sum(item.status == 'failed' for item in results)
    return AssignmentSummary(assignment_id = assignment_id, total = len(results), passed = passed, failed = failed, pending = len(results) - passed - failed, reports = results)


@app.get('/assignments/{assignment_id}/view', response_class = HTMLResponse, summary = 'Открыть сводку в браузере')
def assignment_view(assignment_id: AssignmentId) -> str:
    return render_summary(assignment_reports(assignment_id))
