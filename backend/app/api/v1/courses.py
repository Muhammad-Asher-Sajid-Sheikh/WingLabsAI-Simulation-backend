from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.deps import get_current_user, get_optional_user
from app.db.session import get_db
from app.models.course import Course, Module, Page
from app.models.progress import Enrollment
from app.models.user import User
from app.schemas.course import CourseDetail, CourseListItem, ModuleOut, PageOut, PageSummary
from app.services import progress_service

router = APIRouter(prefix="/courses", tags=["courses"])


def _get_published_course(db: Session, slug: str) -> Course:
    course = db.scalar(
        select(Course)
        .where(Course.slug == slug, Course.is_published.is_(True))
        .options(selectinload(Course.modules).selectinload(Module.pages))
    )
    if course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Course not found")
    return course


@router.get("", response_model=list[CourseListItem])
def list_courses(db: Session = Depends(get_db), user: User | None = Depends(get_optional_user)):
    """Course catalogue. Public; includes the user's progress when a token is sent."""
    courses = db.scalars(select(Course).where(Course.is_published.is_(True)).order_by(Course.id)).all()
    totals = progress_service.course_totals(db)
    reads = progress_service.user_course_reads(db, user.id) if user else {}
    return [
        CourseListItem(
            id=c.id,
            slug=c.slug,
            title=c.title,
            description=c.description,
            total_pages=totals.get(c.id, 0),
            completed_pages=reads.get(c.id, 0),
            progress_percent=progress_service.percent(reads.get(c.id, 0), totals.get(c.id, 0)),
        )
        for c in courses
    ]


@router.get("/pages/{page_id}", response_model=PageOut)
def get_page(page_id: int, db: Session = Depends(get_db), user: User | None = Depends(get_optional_user)):
    """One lesson (Markdown). Reading it does NOT give points; call POST /progress/pages/{id}/read for that."""
    page = db.get(Page, page_id)
    if page is None or not page.module.course.is_published:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Page not found")
    course = page.module.course

    ordered = db.scalars(
        select(Page.id).join(Module, Module.id == Page.module_id).where(Module.course_id == course.id).order_by(Module.order, Page.order)
    ).all()
    idx = ordered.index(page.id)
    is_read = bool(user) and page.id in progress_service.read_page_ids(db, user.id, course.id)
    return PageOut(
        id=page.id,
        slug=page.slug,
        title=page.title,
        content_md=page.content_md,
        order=page.order,
        module_id=page.module_id,
        module_title=page.module.title,
        course_id=course.id,
        course_slug=course.slug,
        course_title=course.title,
        is_read=is_read,
        prev_page_id=ordered[idx - 1] if idx > 0 else None,
        next_page_id=ordered[idx + 1] if idx < len(ordered) - 1 else None,
    )


@router.get("/{slug}", response_model=CourseDetail)
def get_course(slug: str, db: Session = Depends(get_db), user: User | None = Depends(get_optional_user)):
    course = _get_published_course(db, slug)
    read_ids = progress_service.read_page_ids(db, user.id, course.id) if user else set()
    modules = [
        ModuleOut(
            id=m.id,
            title=m.title,
            order=m.order,
            pages=[PageSummary(id=p.id, slug=p.slug, title=p.title, order=p.order, is_read=p.id in read_ids) for p in m.pages],
        )
        for m in course.modules
    ]
    total = sum(len(m.pages) for m in course.modules)
    done = len(read_ids)
    enrollment = progress_service.get_enrollment(db, user.id, course.id) if user else None
    return CourseDetail(
        id=course.id,
        slug=course.slug,
        title=course.title,
        description=course.description,
        total_pages=total,
        completed_pages=done,
        progress_percent=progress_service.percent(done, total),
        is_enrolled=enrollment is not None,
        is_completed=total > 0 and done >= total,
        modules=modules,
    )


@router.post("/{slug}/enroll", status_code=status.HTTP_201_CREATED)
def enroll(slug: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Optional: reading a page enrolls the user automatically."""
    course = _get_published_course(db, slug)
    if progress_service.get_enrollment(db, user.id, course.id) is None:
        db.add(Enrollment(user_id=user.id, course_id=course.id))
        db.commit()
    return {"enrolled": True, "course_slug": course.slug}
