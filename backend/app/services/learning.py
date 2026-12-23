import unicodedata
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from sqlalchemy.dialects.postgresql import insert

from app.core.errors import AppError
from app.db.transactions import persist
from app.models.foundation import Branch, Kind, Role, WorkspaceMembership
from app.models.learning import (
    Enrollment,
    LearningFormat,
    Student,
    StudentStatus,
    StudentStatusHistory,
    TeachingUnit,
)
from app.repositories.learning import LearningRepository
from app.schemas.learning import StudentView, UnitView

PRESETS = (
    ("INDIVIDUAL", "Individual", 1, "PER_LESSON"),
    ("PAIR", "Pair", 2, "MONTHLY"),
    ("GROUP", "Group", 8, "MONTHLY"),
)


def seed_formats(db, workspace_id):
    db.execute(
        insert(LearningFormat)
        .values(
            [
                {
                    "workspace_id": workspace_id,
                    "preset": preset,
                    "name": name,
                    "capacity": capacity,
                    "billing_mode": mode,
                }
                for preset, name, capacity, mode in PRESETS
            ]
        )
        .on_conflict_do_nothing(constraint="uq_format_preset")
    )


def name_key(*names):
    return " ".join(unicodedata.normalize("NFKC", " ".join(names)).casefold().split())


def age_on(birthday, day):
    return (
        day.year
        - birthday.year
        - ((day.month, day.day) < (birthday.month, birthday.day))
    )


def validate_birth(data, today):
    if data.birth_date > today:
        raise AppError(422, "validation_error", {"birth_date": "birth_in_future"})
    if age_on(data.birth_date, today) < 18 and not data.guardian_phone:
        raise AppError(422, "validation_error", {"guardian_phone": "guardian_required"})


def check_capacity(count, capacity):
    if count >= capacity:
        raise AppError(409, "unit_full")


class LearningService:
    def __init__(self, db, scope):
        self.db = db
        self.scope = scope
        self.workspace = scope.workspace
        self.member = scope.membership
        self.repo = LearningRepository(db, self.workspace.id)
        self.admin = self.member.role == Role.ADMIN
        self.owner = None if self.admin else self.member.id
        self.now = datetime.now(UTC)
        self.today = self.now.astimezone(ZoneInfo(self.workspace.timezone)).date()

    def options(self):
        branches = (
            None
            if self.admin
            else self.repo.assignments([self.member.id])[self.member.id]
        )
        return self.repo.choices(self.member.id, branches)

    def placement(self, teacher_id, branch_id):
        if self.owner is not None:
            if teacher_id not in (None, self.owner):
                raise AppError(404, "teacher_unavailable")
            teacher_id = self.owner
        teacher = self.repo.get(WorkspaceMembership, teacher_id) if teacher_id else None
        active_teachers = self.repo.teachers().where(
            WorkspaceMembership.id == teacher_id, WorkspaceMembership.active.is_(True)
        )
        row = self.db.execute(active_teachers).one_or_none() if teacher else None
        if not row or not row[1].active:
            raise AppError(
                422, "validation_error", {"teacher_id": "teacher_unavailable"}
            )
        if self.workspace.kind == Kind.PERSONAL:
            if branch_id is not None:
                raise AppError(404, "branch_unavailable")
        else:
            branch = self.repo.get(Branch, branch_id) if branch_id else None
            if (
                not branch
                or not branch.active
                or branch_id not in self.repo.assignments([teacher_id])[teacher_id]
            ):
                raise AppError(
                    422, "validation_error", {"branch_id": "branch_unavailable"}
                )
        return teacher_id

    def owned(self, model, record_id, code):
        record = self.repo.get(model, record_id)
        if record is None or (
            self.owner is not None and record.teacher_id != self.owner
        ):
            raise AppError(404, code)
        return record

    def student_view(self, student, enrollment=None, warning=False):
        values = {
            key: getattr(student, key)
            for key in StudentView.model_fields
            if key not in {"age", "format_id", "unit_id", "contact_warning"}
        }
        return StudentView(
            **values,
            age=age_on(student.birth_date, self.today),
            format_id=enrollment.format_id if enrollment else None,
            unit_id=enrollment.unit_id if enrollment else None,
            contact_warning=warning,
        )

    def students(self, filters, page):
        filters.q = name_key(filters.q)
        rows = self.repo.students(
            self.owner, self.today, filters, page.offset, page.limit + 1
        )
        return page.response(
            [self.student_view(student, enrollment) for student, enrollment in rows]
        )

    def student(self, student_id):
        student = self.owned(Student, student_id, "student_unavailable")
        return self.student_view(student, self.repo.enrollment(student.id, self.today))

    def update_student(self, data, student_id=None):
        student = (
            self.owned(Student, student_id, "student_unavailable")
            if student_id
            else None
        )
        teacher_id = self.placement(data.teacher_id, data.branch_id)
        validate_birth(data, self.today)
        normalized = name_key(data.last_name, data.first_name, data.middle_name)
        if self.repo.duplicate(normalized, data.birth_date, student_id):
            raise AppError(409, "student_duplicate")
        previous = (
            (student.status, student.teacher_id, student.branch_id) if student else None
        )
        values = data.model_dump(exclude={"teacher_id"})
        values.update(teacher_id=teacher_id, name_key=normalized)
        if student is None:
            student = Student(workspace_id=self.workspace.id, **values)
            self.db.add(student)
        else:
            for key, value in values.items():
                setattr(student, key, value)
        persist(self.db, commit=False)
        if previous != (student.status, student.teacher_id, student.branch_id):
            self.add_history(student)
        enrollment = self.repo.enrollment(student.id, self.today)
        if (
            enrollment
            and previous
            and previous[1:] != (student.teacher_id, student.branch_id)
        ):
            enrollment.ends_on = self.today
            enrollment.closed_at = self.now
            enrollment = None
        warning = self.repo.contact_match(student, self.owner)
        persist(self.db)
        return self.student_view(student, enrollment, warning)

    def add_history(self, student):
        self.db.add(
            StudentStatusHistory(
                workspace_id=self.workspace.id,
                student_id=student.id,
                teacher_id=student.teacher_id,
                branch_id=student.branch_id,
                status=student.status,
                changed_at=self.now,
                effective_on=self.today,
            )
        )

    def change_status(self, student_id, status):
        student = self.owned(Student, student_id, "student_unavailable")
        if student.status != status:
            student.status = status
            self.add_history(student)
            persist(self.db)
        return self.student_view(student, self.repo.enrollment(student.id, self.today))

    def history(self, student_id):
        student = self.owned(Student, student_id, "student_unavailable")
        enrollments = self.repo.enrollment_history(student_id)
        statuses = self.repo.student_history(student.id)
        if not self.admin:
            enrollments = [
                item for item in enrollments if item.teacher_id == self.owner
            ]
            statuses = [item for item in statuses if item.teacher_id == self.owner]
        return {
            "statuses": statuses,
            "enrollments": enrollments,
        }

    def delete_student(self, student_id):
        student = self.owned(Student, student_id, "student_unavailable")
        from app.repositories.finance import FinanceRepository

        if FinanceRepository(self.db, self.workspace.id).has_statements(
            student.id
        ) or self.repo.enrollment_history(student.id):
            raise AppError(409, "student_has_history")
        from app.repositories.schedule import ScheduleRepository

        if ScheduleRepository(self.db, self.workspace.id).student_has_lessons(
            student.id
        ):
            raise AppError(409, "student_has_history")
        self.db.delete(student)
        persist(self.db)

    def update_format(self, data, format_id=None, *, commit=True):
        self.scope.room_manager()
        record = self.repo.get(LearningFormat, format_id) if format_id else None
        if format_id and record is None:
            raise AppError(404, "format_unavailable")
        if self.repo.format_named(data.name, format_id):
            raise AppError(409, "name_taken", {"name": "name_taken"})
        if record:
            if (
                data.capacity < self.repo.max_unit_size(record.id, self.today)
                or (data.capacity == 1 and self.repo.format_in_use(record.id))
                or (
                    record.capacity == 1
                    and data.capacity > 1
                    and self.open_individuals(record.id)
                )
            ):
                raise AppError(409, "format_capacity_in_use")
            if (
                record.preset == "PAIR"
                and data.capacity != 2
                or record.preset == "INDIVIDUAL"
                and data.capacity != 1
            ):
                raise AppError(422, "validation_error", {"capacity": "preset_capacity"})
            if record.preset == "GROUP" and data.capacity < 3:
                raise AppError(422, "validation_error", {"capacity": "preset_capacity"})
            for key, value in data.model_dump().items():
                setattr(record, key, value)
        else:
            record = LearningFormat(workspace_id=self.workspace.id, **data.model_dump())
            self.db.add(record)
        persist(self.db, commit=commit)
        return record

    def open_individuals(self, format_id):
        return (
            self.db.scalar(
                self.repo.records(Enrollment)
                .where(
                    Enrollment.format_id == format_id,
                    Enrollment.unit_id.is_(None),
                    Enrollment.ends_on.is_(None),
                )
                .limit(1)
            )
            is not None
        )

    def unit_view(self, record, capacity, count):
        values = {
            key: getattr(record, key)
            for key in UnitView.model_fields
            if key not in {"capacity", "member_count"}
        }
        return UnitView(**values, capacity=capacity, member_count=count)

    def units(self, filters, page):
        records = self.repo.units(
            self.owner, self.today, filters, page.offset, page.limit + 1
        )
        return page.response([self.unit_view(*row) for row in records])

    def update_unit(self, data, unit_id=None):
        unit = (
            self.owned(TeachingUnit, unit_id, "unit_unavailable") if unit_id else None
        )
        teacher = self.placement(data.teacher_id, data.branch_id)
        fmt = self.repo.get(LearningFormat, data.format_id)
        if (
            not fmt
            or fmt.capacity == 1
            or (not fmt.active and (unit is None or unit.format_id != fmt.id))
        ):
            raise AppError(422, "validation_error", {"format_id": "format_unavailable"})
        enrollments = (
            self.repo.active_unit_enrollments(unit.id, self.today) if unit else []
        )
        if enrollments and (unit.teacher_id, unit.branch_id, unit.format_id) != (
            teacher,
            data.branch_id,
            fmt.id,
        ):
            raise AppError(409, "unit_has_members")
        values = data.model_dump(exclude={"teacher_id"})
        if unit:
            for key, value in values.items():
                setattr(unit, key, value)
        else:
            unit = TeachingUnit(
                workspace_id=self.workspace.id, teacher_id=teacher, **values
            )
            self.db.add(unit)
        unit.teacher_id = teacher
        if not unit.active:
            for enrollment in enrollments:
                enrollment.ends_on = self.today
                enrollment.closed_at = self.now
        persist(self.db)
        return self.unit_view(
            unit, fmt.capacity, len(enrollments) if unit.active else 0
        )

    def unit_members(self, unit_id):
        unit = self.owned(TeachingUnit, unit_id, "unit_unavailable")
        return [
            self.student_view(student, self.repo.enrollment(student.id, self.today))
            for student in self.repo.unit_members(unit.id, self.today)
        ]

    def assign(self, student_id, data):
        student = self.owned(Student, student_id, "student_unavailable")
        current = self.repo.enrollment(student.id, self.today)
        unit = None
        if data.unit_id:
            unit = self.owned(TeachingUnit, data.unit_id, "unit_unavailable")
            if (
                not unit.active
                or unit.teacher_id != student.teacher_id
                or unit.branch_id != student.branch_id
            ):
                raise AppError(422, "unit_unavailable")
            if data.format_id is not None and data.format_id != unit.format_id:
                raise AppError(422, "format_unavailable")
        format_id = unit.format_id if unit else data.format_id
        if current and (current.format_id, current.unit_id) == (
            format_id,
            data.unit_id,
        ):
            return self.student_view(student, current)
        if format_id:
            fmt = self.repo.get(LearningFormat, format_id)
            if not fmt or not fmt.active or (fmt.capacity == 1) == bool(unit):
                raise AppError(422, "format_unavailable")
            if student.status != StudentStatus.ACTIVE:
                raise AppError(409, "student_inactive")
            if unit:
                check_capacity(
                    len(self.repo.active_unit_enrollments(unit.id, self.today)),
                    fmt.capacity,
                )
        if current:
            current.ends_on = self.today
            current.closed_at = self.now
            persist(self.db, commit=False)
        enrollment = None
        if format_id:
            enrollment = Enrollment(
                workspace_id=self.workspace.id,
                student_id=student.id,
                teacher_id=student.teacher_id,
                format_id=format_id,
                unit_id=data.unit_id,
                starts_on=self.today,
                opened_at=self.now,
            )
            self.db.add(enrollment)
        persist(self.db)
        return self.student_view(student, enrollment)
