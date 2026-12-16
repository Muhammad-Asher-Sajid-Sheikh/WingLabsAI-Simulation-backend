from pydantic import BaseModel


class PageSummary(BaseModel):
    id: int
    slug: str
    title: str
    order: int
    is_read: bool = False


class ModuleOut(BaseModel):
    id: int
    title: str
    order: int
    pages: list[PageSummary]


class CourseListItem(BaseModel):
    id: int
    slug: str
    title: str
    description: str
    total_pages: int
    completed_pages: int
    progress_percent: int


class CourseDetail(CourseListItem):
    is_enrolled: bool
    is_completed: bool
    modules: list[ModuleOut]


class PageOut(BaseModel):
    id: int
    slug: str
    title: str
    content_md: str
    order: int
    module_id: int
    module_title: str
    course_id: int
    course_slug: str
    course_title: str
    is_read: bool
    prev_page_id: int | None
    next_page_id: int | None
