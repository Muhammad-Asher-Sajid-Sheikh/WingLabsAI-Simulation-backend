from datetime import datetime

from pydantic import BaseModel


class EligibilityOut(BaseModel):
    course_slug: str
    eligible: bool
    completed_pages: int
    total_pages: int
    already_issued: bool
    certificate_code: str | None = None


class CertificateOut(BaseModel):
    id: int
    code: str
    course_id: int
    course_slug: str
    course_title: str
    recipient_name: str
    issued_at: datetime


class VerifyOut(BaseModel):
    valid: bool
    code: str
    recipient_name: str | None = None
    course_title: str | None = None
    issued_at: datetime | None = None
