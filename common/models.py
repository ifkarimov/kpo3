from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, StringConstraints


AssignmentId = Annotated[str, StringConstraints(strip_whitespace = True, min_length = 1, max_length = 100, pattern = r'^[\w-]+$')]
StudentName = Annotated[str, StringConstraints(strip_whitespace = True, min_length = 1, max_length = 150)]
MAX_FILE_SIZE = 8 * 1024 * 1024


class Submission(BaseModel):
    submission_id: UUID
    student: StudentName
    assignment_id: AssignmentId
    filename: str
    submitted_at: datetime


class Report(BaseModel):
    submission_id: UUID
    status: Literal['passed', 'failed']
    successful: bool
    details: str
    checked_at: datetime


class SubmissionResult(Submission):
    status: Literal['passed', 'failed', 'pending']
    successful: bool | None
    details: str
    checked_at: datetime | None


class AssignmentSummary(BaseModel):
    assignment_id: str
    total: int
    passed: int
    failed: int
    pending: int
    reports: list[SubmissionResult]
