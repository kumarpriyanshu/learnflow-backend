### LearnFlow – Django Backend

LearnFlow is a minimal learning platform backend where **courses** are composed of **modules**, which contain polymorphic **lessons** (video, quiz, PDF, and future types like live webinars). It focuses on clean separation between **domain logic** and **data access**, strict OOP, and SOLID-friendly abstractions.

---

### Stack & Requirements

- **Language**: Python 3.10+
- **Framework**: Django 5.x
- **Database**: SQLite (default Django setup)

Install dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Apply migrations:

```bash
python manage.py migrate
```

Run tests:

```bash
python manage.py test
```

---

### Domain Model & Architecture

- **User / UserProfile**
  - Uses Django’s built-in `User`.
  - `UserProfile` adds a **role**: `admin`, `instructor`, `student`.

- **Course → Module → Lesson**
  - `Course` has many `Module`s.
  - `Module` has many `Lesson`s.
  - `Lesson` has a `lesson_type` (video, quiz, pdf) and a flexible `metadata` `JSONField` for type‑specific data (video URL, quiz config, etc.).

- **Enrollment**
  - `Enrollment(student, course, status)` tracks which students are enrolled in which courses.
  - Status is one of `active`, `cancelled`, `completed`.

- **LessonProgress**
  - Represents a student’s progress per lesson: `in_progress` or `completed`.
  - Uniquely keyed by `(enrollment, lesson)` to avoid duplicates.

High‑level layering:

- **Django models (`models.py`)**: persistence schema only.
- **Domain services (`domain.py`)**:
  - `EnrollmentService`
  - `ProgressService`
  - `CourseService`
  - Custom domain errors (e.g. `AccessDeniedError`, `CourseHasActiveEnrollmentsError`).
- **Repository interfaces (`domain.py`)**:
  - `CourseRepository`
  - `EnrollmentRepository`
  - `ProgressRepository`
- **Django implementations (`repositories.py`)**:
  - `DjangoCourseRepository`
  - `DjangoEnrollmentRepository`
  - `DjangoProgressRepository`
- **HTTP layer (`views.py`, `urls.py`)**:
  - Very thin endpoints that delegate to services.

This separation keeps the **business logic independent** from Django/SQLite and aligns with SOLID, particularly the **Dependency Inversion Principle**.

  - Validates that the `lesson_id` belongs to the given `course_id`.
  - Delegates to `ProgressRepository.mark_completed`, which is explicitly **idempotent**:
    - First call creates `LessonProgress` with status `completed`.
    - subsequent calls simply keep it in the `completed` state without creating duplicates.

- **Course progress percentage**

```python
ProgressService.calculate_course_progress(student_id, course_id) -> float
```

- Steps:
  - Ensures the student can access the course (active enrollment).
  - Asks the repository for the **total number of lessons** in the course.
  - Asks for the **count of completed lessons** for that enrollment.
  - Returns a **percentage (0–100)**, rounded to 2 decimal places.
  - If a course has no lessons, progress is defined as `0.0` to avoid division errors.

---
### Tests

Core business logic tests live in `learning/tests.py` and focus on **domain services**, not the HTTP layer:

- **In-memory repositories**
  - `InMemoryCourseRepository`
  - `InMemoryEnrollmentRepository`
  - `InMemoryProgressRepository`
  - They implement the same ABC interfaces as the Django repositories, proving that the services are storage‑agnostic.

- **Enrollment tests**
  - Enrolling a student creates an active enrollment.
  - Re‑enrolling the same student in the same course raises `EnrollmentAlreadyExistsError`.

- **Progress tests**
  - Marking a lesson complete is idempotent (no duplicate completions).
  - Students without enrollment cannot mark progress (`AccessDeniedError`).
  - Lessons not belonging to a course cannot be completed for that course.
  - Progress percentages are calculated correctly (e.g. 2 of 3 lessons → 66.67%).
  - Courses with zero lessons yield 0.0% progress.

- **Course deletion tests**
  - Attempting to delete a course with active enrollments raises `CourseHasActiveEnrollmentsError`.
  - Deleting a course without active enrollments succeeds and records the deletion.

Run tests with:

```bash
python manage.py test
```

---

### Lightweight UML / System Design (Textual)

High‑level class relationships:

- `User 1 ─── 1 UserProfile`
- `User (instructor) 1 ─── * Course`
- `Course 1 ─── * Module`
- `Module 1 ─── * Lesson`
- `User (student) 1 ─── * Enrollment * ─── 1 Course`
- `Enrollment 1 ─── * LessonProgress * ─── 1 Lesson`

Service and repository boundaries:

- `EnrollmentService` → `EnrollmentRepository`
- `ProgressService` → `EnrollmentRepository`, `CourseRepository`, `ProgressRepository`, `AccessPolicy`
- `CourseService` → `EnrollmentRepository`

This separation lets you evolve the system (add lesson types, swap storage, add payment checks) with minimal impact on existing code.

