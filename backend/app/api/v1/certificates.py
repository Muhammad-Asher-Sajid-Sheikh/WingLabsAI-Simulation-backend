from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.certificate import Certificate
from app.models.course import Course
from app.models.user import User
from app.schemas.certificate import CertificateOut, EligibilityOut, VerifyOut
from app.services import certificate_service
from app.services.certificate_service import CertificateError

router = APIRouter(prefix="/certificates", tags=["certificates"])


def _course_by_slug(db: Session, slug: str) -> Course:
    course = db.scalar(select(Course).where(Course.slug == slug, Course.is_published.is_(True)))
    if course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found")
    return course


def _out(db: Session, cert: Certificate) -> CertificateOut:
    course = db.get(Course, cert.course_id)
    return CertificateOut(
        id=cert.id,
        code=cert.code,
        course_id=course.id,
        course_slug=course.slug,
        course_title=course.title,
        recipient_name=cert.recipient_name,
        issued_at=cert.issued_at,
    )


@router.get("", response_model=list[CertificateOut])
def my_certificates(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    certs = db.scalars(select(Certificate).where(Certificate.user_id == user.id).order_by(Certificate.id.desc())).all()
    return [_out(db, c) for c in certs]


@router.get("/eligibility/{course_slug}", response_model=EligibilityOut)
def eligibility(course_slug: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    course = _course_by_slug(db, course_slug)
    eligible, read, total = certificate_service.check_eligibility(db, user, course)
    cert = certificate_service.get_certificate(db, user.id, course.id)
    return EligibilityOut(
        course_slug=course.slug,
        eligible=eligible,
        completed_pages=read,
        total_pages=total,
        already_issued=cert is not None,
        certificate_code=cert.code if cert else None,
    )


@router.get("/verify/{code}", response_model=VerifyOut)
def verify(code: str, db: Session = Depends(get_db)):
    """Public: anyone (e.g. an employer scanning the QR code) can check a certificate."""
    cert = db.scalar(select(Certificate).where(Certificate.code == code.strip().upper()))
    if cert is None:
        return VerifyOut(valid=False, code=code)
    course = db.get(Course, cert.course_id)
    return VerifyOut(valid=True, code=cert.code, recipient_name=cert.recipient_name, course_title=course.title, issued_at=cert.issued_at)


@router.post("/{course_slug}", response_model=CertificateOut, status_code=status.HTTP_201_CREATED)
def issue(course_slug: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Issue (or fetch the already issued) certificate once every page of the course has been read."""
    course = _course_by_slug(db, course_slug)
    try:
        cert = certificate_service.issue_certificate(db, user, course)
    except CertificateError as exc:
        raise HTTPException(exc.status_code, exc.message)
    return _out(db, cert)


@router.get("/{code}/pdf")
def download_pdf(code: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    cert = db.scalar(select(Certificate).where(Certificate.code == code.strip().upper(), Certificate.user_id == user.id))
    if cert is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Certificate not found")
    course = db.get(Course, cert.course_id)
    pdf = certificate_service.render_pdf(cert, course.title)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="certificate-{cert.code}.pdf"'},
    )
