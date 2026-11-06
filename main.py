from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from db import get_db
from models import Course, Enrollment, Student
from schemas import (
    CourseOut,
    CourseStats,
    EnrollmentDetail,
    EnrollmentIn,
    EnrollmentOut,
    StudentIn,
    StudentOut,
)

app = FastAPI(title="Course Catalog API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

SessionDep = Annotated[Session, Depends(get_db)]

# Constraint name -> API response mapping
CONSTRAINT_ERRORS = {
    "students_email_key": (409, "Student with this email already exists"),
    "enrollments_course_id_student_id_key": (409, "Student is already enrolled in this course"),
    "enrollments_course_id_fkey": (404, "Course not found"),
    "enrollments_student_id_fkey": (404, "Student not found"),
}


def raise_http_error(exc: IntegrityError):
    constraint_name = getattr(exc.orig.diag, "constraint_name", None)
    known = CONSTRAINT_ERRORS.get(constraint_name)
    if known is None:
        raise exc  # Неизвестная ошибка — пусть будет 500
    status_code, detail = known
    raise HTTPException(status_code=status_code, detail=detail) from exc


def pagination(
    page: Annotated[int, Query(ge=1, description="Page number, starting from 1")] = 1,
    page_size: Annotated[
        int, Query(ge=1, le=100, description="Items per page (1-100)")
    ] = 20,
) -> dict[str, int]:
    return {"offset": (page - 1) * page_size, "limit": page_size}


@app.get("/")
def read_root():
    return {"message": "Course Catalog API is running"}


@app.get("/courses", response_model=list[CourseOut])
def list_courses(
    db: SessionDep,
    is_elective: bool | None = None,
    sort: Literal["popular", "title"] = "popular",
    q: str | None = None,
    p: dict = Depends(pagination),
):
    stmt = select(Course)

    if q is not None:
        stmt = stmt.where(Course.title.ilike(f"%{q}%"))

    if is_elective is not None:
        stmt = stmt.where(Course.is_elective == is_elective)

    if sort == "title":
        stmt = stmt.order_by(Course.title, Course.id)
    else:
        stmt = stmt.order_by(Course.likes.desc(), Course.id)

    stmt = stmt.limit(p["limit"]).offset(p["offset"])
    return db.scalars(stmt).all()


@app.get("/courses/{course_id}", response_model=CourseOut)
def get_course(course_id: str, db: SessionDep):
    course = db.get(Course, course_id)
    if course is None:
        raise HTTPException(status_code=404, detail="Course not found")
    return course


@app.post("/courses/{course_id}/like", response_model=CourseOut)
def like_course(course_id: str, db: SessionDep):
    stmt = (
        update(Course)
        .where(Course.id == course_id)
        .values(likes=Course.likes + 1)
        .returning(Course)
    )
    course = db.scalars(stmt).one_or_none()
    if course is None:
        raise HTTPException(status_code=404, detail="Course not found")
    db.commit()
    return course


@app.post("/students", response_model=StudentOut, status_code=201)
def create_student(data: StudentIn, db: SessionDep):
    student = Student(name=data.name, email=data.email)
    db.add(student)
    try:
        db.commit()
    except IntegrityError as exc:
        raise_http_error(exc)
    db.refresh(student)
    return student


@app.post("/enrollments", response_model=EnrollmentOut, status_code=201)
def create_enrollment(data: EnrollmentIn, db: SessionDep):
    enrollment = Enrollment(course_id=data.course_id, student_id=data.student_id)
    db.add(enrollment)
    try:
        db.commit()
    except IntegrityError as exc:
        raise_http_error(exc)
    db.refresh(enrollment)
    return enrollment


@app.get("/enrollments", response_model=list[EnrollmentDetail])
def list_enrollments(db: SessionDep):
    stmt = select(Enrollment).options(
        selectinload(Enrollment.course),
        selectinload(Enrollment.student)
    ).order_by(Enrollment.id)

    enrollments = db.scalars(stmt).all()

    # Мапим в плоскую схему EnrollmentDetail
    result = []
    for e in enrollments:
        result.append({
            "id": e.id,
            "course_id": e.course_id,
            "course_title": e.course.title if e.course else "",
            "student_id": e.student_id,
            "student_name": e.student.name if e.student else "",
            "enrolled_at": e.enrolled_at
        })
    return result


@app.get("/stats/courses", response_model=list[CourseStats])
def course_stats(db: SessionDep):
    enrolled = func.count(Enrollment.id).label("enrolled")
    stmt = (
        select(Course.id.label("course_id"), enrolled)
        .outerjoin(Course.enrollments)
        .group_by(Course.id)
        .order_by(enrolled.desc(), Course.id)
    )
    return db.execute(stmt).all()