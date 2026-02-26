from __future__ import annotations

from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, JsonResponse
from django.views.decorators.http import require_GET, require_POST

from .domain import ProgressService
from .repositories import (
    DjangoCourseRepository,
    DjangoEnrollmentRepository,
    DjangoProgressRepository,
)


def _build_progress_service() -> ProgressService:
    enrollment_repo = DjangoEnrollmentRepository()
    progress_repo = DjangoProgressRepository()
    course_repo = DjangoCourseRepository()
    return ProgressService(
        enrollment_repo=enrollment_repo,
        progress_repo=progress_repo,
        course_repo=course_repo,
    )


@login_required
@require_POST
def mark_lesson_complete(request: HttpRequest, course_id: int, lesson_id: int):
    service = _build_progress_service()
    service.mark_lesson_complete(
        student_id=request.user.id,
        course_id=course_id,
        lesson_id=lesson_id,
    )
    return JsonResponse({"status": "ok"})


@login_required
@require_GET
def course_progress(request: HttpRequest, course_id: int):
    service = _build_progress_service()
    percentage = service.calculate_course_progress(
        student_id=request.user.id,
        course_id=course_id,
    )
    return JsonResponse({"course_id": course_id, "progress": percentage})

from django.shortcuts import render

# Create your views here.
