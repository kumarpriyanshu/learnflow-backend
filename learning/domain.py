from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Protocol


class AccessDeniedError(Exception):
    """Raised when a student tries to access a resource they do not own."""


class EnrollmentAlreadyExistsError(Exception):
    """Raised when the student is already enrolled in a course."""


class EnrollmentNotFoundError(Exception):
    """Raised when enrollment is required but missing."""


class CourseHasActiveEnrollmentsError(Exception):
    """Raised when trying to delete a course that has active students."""


class LessonType(str, Enum):
    VIDEO = "video"
    QUIZ = "quiz"
    PDF = "pdf"


@dataclass(frozen=True, slots=True)
class LessonDTO:
    id: int
    module_id: int
    title: str
    order: int
    lesson_type: LessonType


@dataclass(frozen=True, slots=True)
class EnrollmentDTO:
    id: int
    student_id: int
    course_id: int
    status: str


@dataclass(frozen=True, slots=True)
class LessonProgressDTO:
    id: int
    enrollment_id: int
    lesson_id: int
    status: str


class CourseRepository(ABC):
    """Abstraction over course-related persistence."""

    @abstractmethod
    def get_course_lesson_ids(self, course_id: int) -> list[int]:
        """Return ordered list of lesson IDs for a course."""


class EnrollmentRepository(ABC):
    """Abstraction over enrollments."""

    @abstractmethod
    def get_enrollment(self, student_id: int, course_id: int) -> EnrollmentDTO | None:
        ...

    @abstractmethod
    def create_enrollment(self, student_id: int, course_id: int) -> EnrollmentDTO:
        ...

    @abstractmethod
    def has_active_enrollments(self, course_id: int) -> bool:
        ...

    @abstractmethod
    def delete_course(self, course_id: int) -> None:
        ...


class ProgressRepository(ABC):
    """Abstraction over lesson-level progress."""

    @abstractmethod
    def mark_completed(self, enrollment_id: int, lesson_id: int) -> LessonProgressDTO:
        """Idempotently mark a lesson as completed."""

    @abstractmethod
    def count_completed_lessons(self, enrollment_id: int) -> int:
        ...

    @abstractmethod
    def count_total_lessons_for_course(self, course_id: int) -> int:
        ...


class AccessPolicy(Protocol):
    """Defines how we validate access to a course."""

    def ensure_can_access_course(self, student_id: int, course_id: int) -> EnrollmentDTO:
        ...


class DefaultAccessPolicy:
    """Simple access policy based on active enrollment."""

    def __init__(self, enrollment_repo: EnrollmentRepository) -> None:
        self._enrollment_repo = enrollment_repo

    def ensure_can_access_course(self, student_id: int, course_id: int) -> EnrollmentDTO:
        enrollment = self._enrollment_repo.get_enrollment(student_id, course_id)
        if enrollment is None or enrollment.status != "active":
            raise AccessDeniedError(
                "Student must purchase/enroll in the course before accessing it."
            )
        return enrollment


class EnrollmentService:
    """High-level use cases around enrolling students."""

    def __init__(self, enrollment_repo: EnrollmentRepository) -> None:
        self._enrollment_repo = enrollment_repo

    def enroll(self, student_id: int, course_id: int) -> EnrollmentDTO:
        existing = self._enrollment_repo.get_enrollment(student_id, course_id)
        if existing is not None and existing.status == "active":
            raise EnrollmentAlreadyExistsError("Student is already enrolled in this course.")
        return self._enrollment_repo.create_enrollment(student_id, course_id)


class ProgressService:
    """Business logic around lesson completion and course progress."""

    def __init__(
        self,
        enrollment_repo: EnrollmentRepository,
        progress_repo: ProgressRepository,
        course_repo: CourseRepository,
        access_policy: AccessPolicy | None = None,
    ) -> None:
        self._enrollment_repo = enrollment_repo
        self._progress_repo = progress_repo
        self._course_repo = course_repo
        self._access_policy = access_policy or DefaultAccessPolicy(enrollment_repo)

    def mark_lesson_complete(self, student_id: int, course_id: int, lesson_id: int) -> None:
        enrollment = self._access_policy.ensure_can_access_course(student_id, course_id)

        lesson_ids = self._course_repo.get_course_lesson_ids(course_id)
        if lesson_id not in lesson_ids:
            raise AccessDeniedError("Lesson does not belong to this course.")

        self._progress_repo.mark_completed(enrollment.id, lesson_id)

    def calculate_course_progress(self, student_id: int, course_id: int) -> float:
        enrollment = self._access_policy.ensure_can_access_course(student_id, course_id)

        total_lessons = self._progress_repo.count_total_lessons_for_course(course_id)
        if total_lessons == 0:
            return 0.0

        completed = self._progress_repo.count_completed_lessons(enrollment.id)
        return round((completed / total_lessons) * 100, 2)


class CourseService:
    """Course-level operations such as safe deletion."""

    def __init__(self, enrollment_repo: EnrollmentRepository) -> None:
        self._enrollment_repo = enrollment_repo

    def delete_course(self, course_id: int) -> None:
        if self._enrollment_repo.has_active_enrollments(course_id):
            raise CourseHasActiveEnrollmentsError(
                "Cannot delete a course that still has active students enrolled."
            )
        self._enrollment_repo.delete_course(course_id)

