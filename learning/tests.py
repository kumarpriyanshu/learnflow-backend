from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

from django.test import SimpleTestCase

from .domain import (
    AccessDeniedError,
    CourseRepository,
    CourseService,
    EnrollmentAlreadyExistsError,
    EnrollmentDTO,
    EnrollmentRepository,
    LessonProgressDTO,
    ProgressRepository,
    ProgressService,
)


@dataclass
class _EnrollmentRow:
    id: int
    student_id: int
    course_id: int
    status: str = "active"


@dataclass
class _ProgressRow:
    id: int
    enrollment_id: int
    lesson_id: int
    status: str = "completed"


class InMemoryCourseRepository(CourseRepository):
    def __init__(self) -> None:
        self._course_lessons: Dict[int, List[int]] = {}

    def add_course_lessons(self, course_id: int, lesson_ids: List[int]) -> None:
        self._course_lessons[course_id] = list(lesson_ids)

    def get_course_lesson_ids(self, course_id: int) -> list[int]:
        return self._course_lessons.get(course_id, [])


class InMemoryEnrollmentRepository(EnrollmentRepository):
    def __init__(self) -> None:
        self._enrollments: Dict[Tuple[int, int], _EnrollmentRow] = {}
        self._next_id = 1
        self.deleted_courses: list[int] = []

    def _to_dto(self, row: _EnrollmentRow) -> EnrollmentDTO:
        return EnrollmentDTO(
            id=row.id,
            student_id=row.student_id,
            course_id=row.course_id,
            status=row.status,
        )

    def get_enrollment(self, student_id: int, course_id: int) -> EnrollmentDTO | None:
        row = self._enrollments.get((student_id, course_id))
        return self._to_dto(row) if row else None

    def create_enrollment(self, student_id: int, course_id: int) -> EnrollmentDTO:
        key = (student_id, course_id)
        if key in self._enrollments:
            row = self._enrollments[key]
        else:
            row = _EnrollmentRow(
                id=self._next_id,
                student_id=student_id,
                course_id=course_id,
            )
            self._next_id += 1
            self._enrollments[key] = row
        return self._to_dto(row)

    def has_active_enrollments(self, course_id: int) -> bool:
        return any(
            row.course_id == course_id and row.status == "active"
            for row in self._enrollments.values()
        )

    def delete_course(self, course_id: int) -> None:
        self.deleted_courses.append(course_id)


class InMemoryProgressRepository(ProgressRepository):
    def __init__(self, course_repo: InMemoryCourseRepository) -> None:
        self._course_repo = course_repo
        self._progress: Dict[Tuple[int, int], _ProgressRow] = {}
        self._next_id = 1

    def _to_dto(self, row: _ProgressRow) -> LessonProgressDTO:
        return LessonProgressDTO(
            id=row.id,
            enrollment_id=row.enrollment_id,
            lesson_id=row.lesson_id,
            status=row.status,
        )

    def mark_completed(self, enrollment_id: int, lesson_id: int) -> LessonProgressDTO:
        key = (enrollment_id, lesson_id)
        if key not in self._progress:
            row = _ProgressRow(
                id=self._next_id,
                enrollment_id=enrollment_id,
                lesson_id=lesson_id,
            )
            self._next_id += 1
            self._progress[key] = row
        else:
            row = self._progress[key]
            row.status = "completed"
        return self._to_dto(row)

    def count_completed_lessons(self, enrollment_id: int) -> int:
        return sum(
            1
            for row in self._progress.values()
            if row.enrollment_id == enrollment_id and row.status == "completed"
        )

    def count_total_lessons_for_course(self, course_id: int) -> int:
        return len(self._course_repo.get_course_lesson_ids(course_id))


class EnrollmentServiceTests(SimpleTestCase):
    def setUp(self) -> None:
        self.repo = InMemoryEnrollmentRepository()
        self.service = CourseService(self.repo)

    def test_enroll_student_first_time(self) -> None:
        from .domain import EnrollmentService

        service = EnrollmentService(self.repo)
        enrollment = service.enroll(student_id=1, course_id=10)

        self.assertEqual(enrollment.student_id, 1)
        self.assertEqual(enrollment.course_id, 10)
        self.assertEqual(enrollment.status, "active")

    def test_enroll_student_twice_raises(self) -> None:
        from .domain import EnrollmentService

        service = EnrollmentService(self.repo)
        service.enroll(student_id=1, course_id=10)

        with self.assertRaises(EnrollmentAlreadyExistsError):
            service.enroll(student_id=1, course_id=10)


class ProgressServiceTests(SimpleTestCase):
    def setUp(self) -> None:
        self.course_repo = InMemoryCourseRepository()
        self.course_repo.add_course_lessons(course_id=10, lesson_ids=[100, 101, 102])
        self.enrollment_repo = InMemoryEnrollmentRepository()

        # Pre-enroll student to satisfy access policy
        self.enrollment = self.enrollment_repo.create_enrollment(student_id=1, course_id=10)

        self.progress_repo = InMemoryProgressRepository(self.course_repo)
        self.service = ProgressService(
            enrollment_repo=self.enrollment_repo,
            progress_repo=self.progress_repo,
            course_repo=self.course_repo,
        )

    def test_mark_lesson_complete_idempotent(self) -> None:
        self.service.mark_lesson_complete(student_id=1, course_id=10, lesson_id=100)
        # Calling again must not raise and should not create duplicates
        self.service.mark_lesson_complete(student_id=1, course_id=10, lesson_id=100)

        completed_count = self.progress_repo.count_completed_lessons(self.enrollment.id)
        self.assertEqual(completed_count, 1)

    def test_mark_lesson_for_non_enrolled_student_denied(self) -> None:
        with self.assertRaises(AccessDeniedError):
            self.service.mark_lesson_complete(student_id=99, course_id=10, lesson_id=100)

    def test_mark_lesson_not_in_course_denied(self) -> None:
        with self.assertRaises(AccessDeniedError):
            self.service.mark_lesson_complete(student_id=1, course_id=10, lesson_id=999)

    def test_course_progress_percentage(self) -> None:
        # Complete two of three lessons
        self.service.mark_lesson_complete(student_id=1, course_id=10, lesson_id=100)
        self.service.mark_lesson_complete(student_id=1, course_id=10, lesson_id=101)

        progress = self.service.calculate_course_progress(student_id=1, course_id=10)
        self.assertEqual(progress, 66.67)

    def test_course_with_no_lessons_has_zero_progress(self) -> None:
        # Enroll the student in another course that currently has no lessons
        self.enrollment_repo.create_enrollment(student_id=1, course_id=999)
        progress = self.service.calculate_course_progress(student_id=1, course_id=999)
        self.assertEqual(progress, 0.0)


class CourseServiceTests(SimpleTestCase):
    def test_delete_course_with_active_enrollments_raises(self) -> None:
        from .domain import CourseHasActiveEnrollmentsError

        repo = InMemoryEnrollmentRepository()
        repo.create_enrollment(student_id=1, course_id=10)
        service = CourseService(repo)

        with self.assertRaises(CourseHasActiveEnrollmentsError):
            service.delete_course(course_id=10)

    def test_delete_course_without_active_enrollments_succeeds(self) -> None:
        repo = InMemoryEnrollmentRepository()
        service = CourseService(repo)

        service.delete_course(course_id=10)
        self.assertIn(10, repo.deleted_courses)

