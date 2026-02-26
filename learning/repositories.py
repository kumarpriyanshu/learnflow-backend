from __future__ import annotations

from typing import Optional

from django.db import transaction

from . import models
from .domain import (
    CourseRepository,
    EnrollmentDTO,
    EnrollmentRepository,
    LessonProgressDTO,
    ProgressRepository,
)


class DjangoCourseRepository(CourseRepository):
    """Course repository backed by Django ORM."""

    def get_course_lesson_ids(self, course_id: int) -> list[int]:
        return list(
            models.Lesson.objects.filter(module__course_id=course_id)
            .order_by("module__order", "order", "id")
            .values_list("id", flat=True)
        )


class DjangoEnrollmentRepository(EnrollmentRepository):
    """Enrollment repository backed by Django ORM."""

    def _to_dto(self, enrollment: models.Enrollment) -> EnrollmentDTO:
        return EnrollmentDTO(
            id=enrollment.id,
            student_id=enrollment.student_id,
            course_id=enrollment.course_id,
            status=enrollment.status,
        )

    def get_enrollment(self, student_id: int, course_id: int) -> Optional[EnrollmentDTO]:
        try:
            enrollment = models.Enrollment.objects.get(
                student_id=student_id,
                course_id=course_id,
            )
        except models.Enrollment.DoesNotExist:
            return None
        return self._to_dto(enrollment)

    def create_enrollment(self, student_id: int, course_id: int) -> EnrollmentDTO:
        enrollment = models.Enrollment.objects.create(
            student_id=student_id,
            course_id=course_id,
        )
        return self._to_dto(enrollment)

    def has_active_enrollments(self, course_id: int) -> bool:
        return models.Enrollment.objects.filter(
            course_id=course_id,
            status=models.EnrollmentStatus.ACTIVE,
        ).exists()

    def delete_course(self, course_id: int) -> None:
        from .models import Course

        Course.objects.filter(id=course_id).delete()


class DjangoProgressRepository(ProgressRepository):
    """Lesson progress repository backed by Django ORM."""

    def _to_dto(self, progress: models.LessonProgress) -> LessonProgressDTO:
        return LessonProgressDTO(
            id=progress.id,
            enrollment_id=progress.enrollment_id,
            lesson_id=progress.lesson_id,
            status=progress.status,
        )

    @transaction.atomic
    def mark_completed(self, enrollment_id: int, lesson_id: int) -> LessonProgressDTO:
        progress, _created = models.LessonProgress.objects.get_or_create(
            enrollment_id=enrollment_id,
            lesson_id=lesson_id,
            defaults={"status": models.LessonProgressStatus.COMPLETED},
        )
        if progress.status != models.LessonProgressStatus.COMPLETED:
            progress.status = models.LessonProgressStatus.COMPLETED
            progress.save(update_fields=["status"])
        return self._to_dto(progress)

    def count_completed_lessons(self, enrollment_id: int) -> int:
        return models.LessonProgress.objects.filter(
            enrollment_id=enrollment_id,
            status=models.LessonProgressStatus.COMPLETED,
        ).count()

    def count_total_lessons_for_course(self, course_id: int) -> int:
        return models.Lesson.objects.filter(module__course_id=course_id).count()

