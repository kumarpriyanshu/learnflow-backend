from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any

from django.conf import settings
from django.db import models


class UserRole(models.TextChoices):
    ADMIN = "admin", "Admin"
    INSTRUCTOR = "instructor", "Instructor"
    STUDENT = "student", "Student"


class UserProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    role = models.CharField(
        max_length=32,
        choices=UserRole.choices,
        default=UserRole.STUDENT,
    )

    def __str__(self) -> str:
        return f"{self.user.username} ({self.role})"


class Course(models.Model):
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    instructor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="courses_taught",
    )
    is_active = models.BooleanField(default=True)

    def __str__(self) -> str:
        return self.title


class Module(models.Model):
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="modules",
    )
    title = models.CharField(max_length=255)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self) -> str:
        return f"{self.course.title} / {self.title}"


class LessonType(models.TextChoices):
    VIDEO = "video", "Video"
    QUIZ = "quiz", "Quiz"
    PDF = "pdf", "PDF"


class Lesson(models.Model):
    module = models.ForeignKey(
        Module,
        on_delete=models.CASCADE,
        related_name="lessons",
    )
    title = models.CharField(max_length=255)
    order = models.PositiveIntegerField(default=0)
    lesson_type = models.CharField(
        max_length=32,
        choices=LessonType.choices,
    )
    # Flexible payload for type-specific data
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self) -> str:
        return f"{self.module} / {self.title} ({self.lesson_type})"


class EnrollmentStatus(models.TextChoices):
    ACTIVE = "active", "Active"
    CANCELLED = "cancelled", "Cancelled"
    COMPLETED = "completed", "Completed"


class Enrollment(models.Model):
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="enrollments",
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="enrollments",
    )
    status = models.CharField(
        max_length=32,
        choices=EnrollmentStatus.choices,
        default=EnrollmentStatus.ACTIVE,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("student", "course")

    def __str__(self) -> str:
        return f"{self.student.username} -> {self.course.title} ({self.status})"


class LessonProgressStatus(models.TextChoices):
    IN_PROGRESS = "in_progress", "In Progress"
    COMPLETED = "completed", "Completed"


class LessonProgress(models.Model):
    enrollment = models.ForeignKey(
        Enrollment,
        on_delete=models.CASCADE,
        related_name="lesson_progress",
    )
    lesson = models.ForeignKey(
        Lesson,
        on_delete=models.CASCADE,
        related_name="progress_entries",
    )
    status = models.CharField(
        max_length=32,
        choices=LessonProgressStatus.choices,
        default=LessonProgressStatus.IN_PROGRESS,
    )
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("enrollment", "lesson")

    def __str__(self) -> str:
        return f"{self.enrollment} / {self.lesson} ({self.status})"


# --- Domain-facing dataclasses (decoupled from ORM) ---


class DomainLessonType(str, Enum):
    VIDEO = "video"
    QUIZ = "quiz"
    PDF = "pdf"


@dataclass(frozen=True, slots=True)
class DomainLesson:
    id: int
    module_id: int
    title: str
    order: int
    lesson_type: DomainLessonType
    metadata: dict[str, Any]


@dataclass(frozen=True, slots=True)
class DomainEnrollment:
    id: int
    student_id: int
    course_id: int
    status: str


@dataclass(frozen=True, slots=True)
class DomainLessonProgress:
    id: int
    enrollment_id: int
    lesson_id: int
    status: str

